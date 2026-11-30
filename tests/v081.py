"""Bundled resource and history regression tests; no hardware or public network."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from d75gateway.history import HistoryStore, SessionHistory, clean_callsign, csv_export
from d75gateway.hosts import load_multi_hosts
from d75gateway.mmdvm import EOT, NULL_SLOW, SILENCE, SYNC, frame
from d75gateway.protocols.dplus import tx_header
from d75gateway.resource_setup import BUNDLED_DIR, check_resources, seed_defaults
from d75gateway.selftests.common import test_header
from d75gateway.sessions.recovery import RecoverySession
from d75gateway.state import LinkStateStore
from d75gateway.web.control import WebControl
from d75gateway.web.server import serve_web


class ResourceDefaultsTests(unittest.TestCase):
    def test_packaged_defaults_and_offline_bootstrap(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            installed = seed_defaults(root)
            self.assertEqual(len(installed), 14)
            self.assertEqual(check_resources(root), {
                'hosts/dplus.txt': 755, 'hosts/dextra.txt': 755, 'hosts/dcs.txt': 1500,
                'audio/en_US': 2970, 'audio/en_GB': 2444,
                'audio/zh_CN_female': 1330, 'audio/zh_CN_male': 1110})
            catalog = load_multi_hosts(root/'hosts')
            self.assertEqual(len(catalog), 3010)
            self.assertIn('XLX002', catalog)
            self.assertEqual(seed_defaults(root), [])
            for name in ('dplus.txt', 'dextra.txt', 'dcs.txt'):
                self.assertEqual((root/'hosts'/name).read_bytes(), (BUNDLED_DIR/'hosts'/name).read_bytes())
                self.assertEqual((root/'hosts/.upstream'/name).read_bytes(),
                                 (BUNDLED_DIR/'hosts/upstream'/name).read_bytes())
            self.assertFalse((root/'hosts/.refresh.json').exists())
            self.assertFalse((root/'hosts/.previous').exists())
            self.assertFalse((root/'hosts/.update.lock').exists())

    def test_existing_local_tables_and_partial_voice_are_not_replaced(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'hosts').mkdir(); (root/'audio').mkdir()
            custom = root/'hosts/dcs.txt'; custom.write_text('XLX002 custom.example\n')
            partial = root/'audio/en_US.ambe'; partial.write_bytes(b'operator partial bank')
            seed_defaults(root)
            self.assertEqual(custom.read_text(), 'XLX002 custom.example\n')
            self.assertFalse((root/'hosts/.upstream/dcs.txt').exists())
            self.assertEqual(partial.read_bytes(), b'operator partial bank')
            self.assertFalse((root/'audio/en_US.indx').exists())

    def test_selective_seed_does_not_touch_explicit_directories(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            seed_defaults(root, audio=False)
            self.assertFalse((root/'audio').exists())
            self.assertTrue((root/'hosts/dplus.txt').is_file())
            self.assertEqual(len(seed_defaults(root, hosts=False)), 8)

    def test_cli_network_seeds_without_download_and_privacy_flag(self):
        from d75gateway import cli, runner
        import sys
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            argv = ['d75gateway','--callsign','N0CALL','--address','00:11:22:33:44:55',
                    '--network','--run','--data-dir',folder,'--reflector','XLX002A',
                    '--hosts-offline','--no-history']
            with patch.object(sys,'argv',argv), patch.object(cli,'run_ref') as run:
                cli.main()
            args, bank = run.call_args[0]
            self.assertEqual(bank.count, 2970)
            self.assertTrue(args.no_history)
            with patch.object(runner,'refresh_hosts',side_effect=AssertionError('unexpected download')):
                catalog, incomplete = runner.prepare_hosts(args, __import__('logging').getLogger('test'))
            self.assertEqual(len(catalog), 3010)
            self.assertFalse(incomplete)
            with patch.object(runner, 'radio_lock') as lock, patch.object(runner,'require_rfcomm'), \
                    patch.object(runner,'HistoryStore') as history, patch.object(runner,'_run_recovery') as loop:
                runner.run_ref(args, bank)
                history.assert_not_called()
                self.assertIsNone(loop.call_args[0][5])
            self.assertFalse((root/'history.sqlite3').exists())


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'history.sqlite3'
        self.logs = []
        self.db = HistoryStore(self.path, retention_days=0, log=self.logs.append)
        self.addCleanup(self.db.close)
        self.wall = time.time()-5
        self.tracker = SessionHistory(self.db, clock=lambda:self.wall)

    def drained(self):
        # Queue completion is only awaited by tests, never in the radio thread.
        deadline = time.monotonic()+3
        while self.db.queue.unfinished_tasks and time.monotonic()<deadline:
            time.sleep(.01)
        self.assertEqual(self.db.queue.unfinished_tasks, 0)

    def add(self, direction, call='W1AW', target='REF030C', now=10, reason='end', frames=3):
        self.tracker.begin(direction, call, target, 'dplus', now)
        for _ in range(frames): self.tracker.voice(direction)
        self.tracker.end(direction, now+1, reason)

    def test_persistence_and_counts(self):
        self.add('RX'); self.add('TX','N0CALL')
        self.drained(); self.db.close()
        reopened = HistoryStore(self.path, retention_days=0)
        try:
            rows = reopened.page({})['rows']
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]['callsign'], 'N0CALL')
            self.assertEqual(rows[1]['voice_frames'], 3)
            self.assertEqual(rows[1]['duration_seconds'], 1)
            self.assertEqual(rows[1]['ended_at']-rows[1]['started_at'], 1)
            self.assertEqual(reopened.stats({})['windows']['1']['TX']['transmissions'], 1)
            if os.name != 'nt':
                self.assertEqual(self.path.stat().st_mode & 0o077, 0)
        finally:
            reopened.close()

    def test_filters_pagination_last_heard_and_statistics(self):
        self.add('RX','W1AW','REF030C'); self.wall += 1
        self.add('RX','W1AW','XLX002A'); self.wall += 1
        self.add('TX','N0CALL','XLX002A'); self.wall += 1
        self.add('RX','K1ABC','REF030C'); self.drained()
        page = self.db.page({'target':'XLX002','limit':'1'})
        self.assertTrue(page['has_more']); self.assertEqual(page['rows'][0]['direction'],'TX')
        self.assertEqual(self.db.page({'target':'XLX002','limit':'1','offset':'1'})['rows'][0]['callsign'],'W1AW')
        self.assertEqual(len(self.db.page({'callsign':'1aw','direction':'RX'})['rows']),2)
        self.assertEqual(len(self.db.page({'from':str(self.wall)})['rows']),1)
        heard = self.db.last_heard({})['rows']
        self.assertEqual([(r['callsign'],r['target']) for r in heard],[('K1ABC','REF030C'),('W1AW','XLX002A')])
        stats = self.db.stats({'target':'XLX002'})['windows']['7']
        self.assertEqual(stats['RX']['transmissions'],1); self.assertEqual(stats['TX']['voice_frames'],3)
        self.assertEqual(self.db.stats({'callsign':'W1AW'})['windows']['30']['RX']['transmissions'],2)

    def test_invalid_filters_and_csv_formula_safety(self):
        for query in ({'callsign':"' OR 1=1"},{'target':'XLX002AA'},{'direction':'all'},
                      {'from':'nan'},{'from':'3','to':'2'},{'limit':'201'},{'offset':'-1'},{'unknown':'x'}):
            with self.assertRaises(ValueError): self.db.page(query)
        self.assertEqual(clean_callsign('\x00bad'),'UNKNOWN')
        self.assertEqual(clean_callsign(' w1aw/p '),'W1AW/P')
        self.assertIn("'=SUM(1+1)", csv_export([{'callsign':'=SUM(1+1)'}]))

    def test_retention_on_reopen(self):
        self.wall -= 91*86400; self.add('RX'); self.tracker.link_state('rw','REF030C','dplus')
        self.wall = time.time()-1; self.add('TX'); self.tracker.link_state('rw','XLX002A','dcs'); self.drained()
        self.db.close()
        recent = HistoryStore(self.path, retention_days=90)
        try:
            deadline = time.monotonic()+3
            while len(recent.page({})['rows'])!=1 and time.monotonic()<deadline: time.sleep(.02)
            self.assertEqual(len(recent.page({})['rows']),1)
            self.assertEqual(recent.page({})['rows'][0]['direction'],'TX')
            self.assertEqual([x['target'] for x in recent.page({},links=True)['rows']],['XLX002A'])
        finally: recent.close()

    def test_link_transitions_and_finish(self):
        self.tracker.link_state('rw','XLX002A','dcs')
        self.tracker.link_state('rw','XLX002A','dcs')
        self.tracker.begin('RX','W1AW','XLX002A','dcs',10)
        self.tracker.voice('RX')
        self.tracker.link_state('waiting','XLX002A','dcs')
        self.tracker.link_state('ro','REF030C','dplus')
        self.tracker.finish(12); self.drained()
        links = self.db.page({},links=True)['rows']
        self.assertEqual([r['event'] for r in links],['disconnected','read_only','lost','linked'])
        self.assertEqual(self.db.page({})['rows'][0]['reason'],'disconnected')
        self.assertEqual(len(self.tracker.active),0)

    def test_bounded_writer_queue_and_failure_does_not_raise(self):
        self.db.close()
        self.db.submit('qso', ())
        self.assertEqual(self.db.status()['dropped'], 1)
        # A locked SQLite writer cannot prevent in-memory enqueue or session closure.
        store = HistoryStore(Path(self.tmp.name)/'locked.sqlite3', retention_days=0, queue_size=2)
        try:
            with closing(sqlite3.connect(str(store.path))) as external:
                external.execute('BEGIN IMMEDIATE')
                tracker = SessionHistory(store)
                start = time.monotonic()
                for i in range(100):
                    tracker.begin('RX','W1AW','REF030C','dplus',i)
                    tracker.end('RX',i+1,'end')
                self.assertLess(time.monotonic()-start, .5)
                self.assertGreater(store.status()['dropped'],0)
                external.rollback()
        finally: store.close()

    def test_unrelated_database_is_not_modified(self):
        other = Path(self.tmp.name)/'other.db'
        with closing(sqlite3.connect(str(other))) as conn:
            conn.execute('CREATE TABLE important (value TEXT)'); conn.commit()
        with self.assertRaises(ValueError): HistoryStore(other)
        with closing(sqlite3.connect(str(other))) as conn:
            self.assertEqual(conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchone()[0], 'important')

    def session(self, tx=True, protocol='dplus', target='REF030C'):
        hosts={target[:6]:(protocol,'127.0.0.1',20001)}
        store=LinkStateStore(None,'N0CALL','C',target,hosts,self.logs.append)
        sent=[]
        s=RecoverySession(None,'N0CALL',sent.append,self.logs.append,hosts,store,None,tx,False)
        s.history=self.tracker
        s.link.target=target;s.link.protocol=protocol
        s.link._state('rw',10)
        return s, sent

    def test_session_tx_multiple_frames_one_read_and_echo_excluded(self):
        s, sent = self.session()
        with patch.object(s.link,'send',return_value=True):
            s.feed(test_header('N0CALL','CQCQCQ  ')+frame(0x11,SILENCE+SYNC)+frame(0x11,SILENCE+NULL_SLOW)+EOT,11)
            s.feed(test_header('N0CALL','       E')+frame(0x11,SILENCE+SYNC)+EOT,12)
        self.drained()
        rows=self.db.page({})['rows']
        self.assertEqual(len(rows),1)
        self.assertEqual((rows[0]['direction'],rows[0]['callsign'],rows[0]['voice_frames'],rows[0]['reason']),('TX','N0CALL',2,'end'))

    def test_session_rx_filters_duplicate_headers_and_gap_fill(self):
        s, sent = self.session()
        good=tx_header(test_header('W1AW','CQCQCQ  '),'REF030C','W1AW','B',42)[17:56]
        bad=tx_header(test_header('K1ABC','CQCQCQ  '),'REF030B','K1ABC','B',43)[17:56]
        s.network_dv(('header',43,bad),10.1)
        s.network_dv(('header',42,good),10.2)
        s.network_dv(('header',42,good),10.21)
        s.network_dv(('voice',42,(0,SILENCE+SYNC)),10.22)
        s.network_dv(('voice',42,(2,SILENCE+NULL_SLOW)),10.25)
        s.network_dv(('end',42,None),10.26)
        with patch.object(s.link,'tick'):
            for i in range(100): s.tick(10.3+i*.02)
        self.drained()
        rows=self.db.page({})['rows']
        self.assertEqual(len(rows),1)
        self.assertEqual((rows[0]['direction'],rows[0]['callsign'],rows[0]['voice_frames'],rows[0]['reason']),('RX','W1AW',2,'end'))
        self.assertEqual(len(sent),5) # header, two real voice frames, one fill, EOT

    def test_session_blocked_tx_and_timeout(self):
        s, _ = self.session(tx=False)
        s.feed(test_header('N0CALL','CQCQCQ  ')+frame(0x11,SILENCE+SYNC)+EOT,11)
        self.assertFalse(self.tracker.active)
        good=tx_header(test_header('W1AW','CQCQCQ  '),'REF030C','W1AW','B',42)[17:56]
        s.network_dv(('header',42,good),12)
        with patch.object(s.link,'tick'):
            s.tick(13.1)
        self.drained()
        self.assertEqual([(r['direction'],r['reason']) for r in self.db.page({})['rows']],[('RX','timeout')])

    def test_actual_authenticated_http_history_and_exports(self):
        self.add('RX'); self.add('TX','N0CALL'); self.tracker.link_state('rw','REF030C','dplus'); self.drained()
        control = WebControl({}, {}, 'en_US', None, 'N0CALL', self.logs.append, history=self.db)
        token='X'*43
        server,thread=serve_web(control,'127.0.0.1',0,token)
        base='http://127.0.0.1:'+str(server.server_address[1])
        def request(path, auth=True, origin=None, method=None):
            headers={'Authorization':'Bearer '+token} if auth else {}
            if origin: headers['Origin']=origin
            r=Request(base+path,headers=headers,method=method)
            try:
                with urlopen(r,timeout=3) as response: return response.status, response.read(), response.headers
            except HTTPError as exc:
                with exc: return exc.code,exc.read(),exc.headers
        try:
            for path in ('/api/history','/api/history/stats','/api/history/links','/api/history/last-heard','/api/history/export'):
                self.assertEqual(request(path,auth=False)[0],401)
                self.assertEqual(request(path,origin='http://evil.invalid')[0],403)
                self.assertEqual(request(path)[0],200)
            self.assertEqual(len(json.loads(request('/api/history?direction=TX')[1])['rows']),1)
            self.assertEqual(len(json.loads(request('/api/history/last-heard')[1])['rows']),1)
            self.assertEqual(request('/api/history?limit=1&limit=2')[0],400)
            self.assertEqual(request('/api/history?direction=bad')[0],400)
            status, raw, headers=request('/api/history/export?format=csv')
            self.assertIn(b'W1AW',raw);self.assertEqual(headers['X-History-Truncated'],'false')
            self.assertIn('attachment',headers['Content-Disposition'])
            status, raw, headers=request('/api/history/export?format=json')
            self.assertEqual(len(json.loads(raw)['rows']),2)
            self.assertEqual(request('/api/history',method='HEAD')[1],b'')
            self.assertEqual(request('/api/history',method='POST')[0],404)
            control.history=None
            self.assertEqual(request('/api/history')[0],503)
        finally:
            server.shutdown();server.server_close();thread.join(timeout=2)

    def test_export_cap_reports_truncation(self):
        self.add('RX');self.add('TX');self.drained()
        with patch('d75gateway.history.MAX_EXPORT',1):
            exported=self.db.page({},export=True)
        self.assertEqual(len(exported['rows']),1); self.assertTrue(exported['has_more'])


if __name__=='__main__':
    unittest.main()
