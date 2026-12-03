"""v0.8 regression tests: no real internet, radio, TTS or codec required."""
import json
import secrets
import struct
import tempfile
import threading
import time
import unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from d75gateway.platform_io import monotonic
from d75gateway.audio import VoiceBank, web_announcement
from d75gateway.platform_io import exclusive_file_lock
from d75gateway.host_update import HostCatalog, HostUpdater, refresh_hosts, parse_table
from d75gateway.hosts import load_multi_hosts
from d75gateway.mmdvm import SILENCE, validate
from d75gateway.resolver import AsyncIPv4Resolver
from d75gateway.state import LinkStateStore
from d75gateway.voice_builder import WORDS, compact_pcm, package, target_text
from d75gateway.web.control import WebControl
from d75gateway.web.server import serve_web
from d75gateway.web.session import WebSession
from tests.run_offline import write_synthetic_bank


class HostTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory(); self.addCleanup(td.cleanup)
        self.path = Path(td.name)
        self.upstream = {'DPlus_Hosts.txt': b'REF030 192.0.2.1\nREF00A 192.0.2.2 L\n',
                         'DExtra_Hosts.txt': b'XRF757 xrf.example\n',
                         'DCS_Hosts.txt': b'DCS002 192.0.2.3 L\nXLX002 old.example\n'}

    def refresh(self, missing=False):
        return refresh_hosts(self.path, missing, self.upstream.__getitem__)

    def test_missing_only_and_metadata(self):
        (self.path/'dcs.txt').write_text('XLX002 custom.example\n')
        out = self.refresh(True)
        self.assertEqual(set(out), {'dplus.txt', 'dextra.txt'})
        self.assertEqual((self.path/'dcs.txt').read_text(), 'XLX002 custom.example\n')
        self.assertIn('REF00A 192.0.2.2 L', (self.path/'dplus.txt').read_text())
        self.assertNotIn('REF00A',load_multi_hosts(self.path))  # unchanged decimal-only radio commands
        self.assertEqual(self.refresh(True), {})

    def test_preserve_existing_and_update_known_upstream(self):
        (self.path/'dcs.txt').write_text('XLX002 custom.example\nDCS802 custom2.example\n')
        self.refresh()
        self.upstream['DPlus_Hosts.txt'] = b'REF030 192.0.2.10\nREF001 192.0.2.11\n'
        self.upstream['DCS_Hosts.txt'] = b'DCS002 192.0.2.30 L\nXLX002 changed.example\n'
        self.refresh()
        table = load_multi_hosts(self.path)
        self.assertEqual(table['REF030'][1], '192.0.2.10')
        self.assertEqual(table['DCS002'][1], '192.0.2.30')
        self.assertEqual(table['XLX002'][1], 'custom.example')
        self.assertEqual(table['DCS802'][1], 'custom2.example')
        self.assertNotIn('REF00A', (self.path/'dplus.txt').read_text())
        self.assertIn('REF00A', (self.path/'.previous'/'dplus.txt').read_text())

    def test_explicit_overrides(self):
        self.refresh()
        (self.path/'dcs.local.txt').write_text('XLX002 explicit.example\n')
        self.upstream['DCS_Hosts.txt'] = b'DCS002 192.0.2.30\nXLX002 new.example\n'
        self.refresh()
        self.assertEqual(load_multi_hosts(self.path)['XLX002'][1], 'explicit.example')
        self.assertEqual((self.path/'dcs.local.txt').read_text(), 'XLX002 explicit.example\n')

    def test_network_failure_does_not_publish(self):
        self.refresh(); before = {p:p.read_bytes() for p in self.path.rglob('*.txt')}
        self.upstream['DPlus_Hosts.txt'] = b'REF030 192.0.2.88\n'
        def failing(name):
            if name == 'DCS_Hosts.txt': raise OSError('simulated offline')
            return self.upstream[name]
        with self.assertRaises(OSError): refresh_hosts(self.path, fetch=failing)
        self.assertEqual(before, {p:p.read_bytes() for p in self.path.rglob('*.txt')})

    def test_bad_download_preserves_every_file(self):
        self.refresh(); before = {p:p.read_bytes() for p in self.path.rglob('*.txt')}
        for raw in (b'<html>error</html>', b'DCS002 999.0.0.1', b'DCS002 https://wrong', b'DCS002', b'X'*2100000):
            self.upstream['DCS_Hosts.txt'] = raw
            with self.assertRaises(ValueError): self.refresh()
            self.assertEqual(before, {p:p.read_bytes() for p in self.path.rglob('*.txt')})

    def test_shrinkage_guard(self):
        self.upstream['DCS_Hosts.txt'] = b''.join(('DCS%03d 192.0.2.3\n'%i).encode() for i in range(20))
        self.refresh(); self.upstream['DCS_Hosts.txt'] = b'DCS002 192.0.2.3\n'
        with self.assertRaisesRegex(ValueError,'shrinkage'): self.refresh()
        self.assertIn('DCS019',load_multi_hosts(self.path))

    def test_parallel_writer_rejected(self):
        with exclusive_file_lock(self.path/'.update.lock'):
            with self.assertRaisesRegex(ValueError,'in progress'): self.refresh()
            self.assertFalse((self.path/'dplus.txt').exists())

    def test_background_update_keeps_active_target(self):
        self.refresh(); catalog = HostCatalog(load_multi_hosts(self.path)); old = catalog.snapshot()
        started, release = threading.Event(), threading.Event()
        self.upstream['DPlus_Hosts.txt'] = b'REF001 192.0.2.10\nREF002 192.0.2.11\n'
        def fetch(name):
            started.set(); self.assertTrue(release.wait(3)); return self.upstream[name]
        u = HostUpdater(self.path,'auto',0,lambda x:None,fetch)
        self.assertTrue(u.request()); self.assertTrue(started.wait(1)); self.assertFalse(u.request())
        u.tick(catalog,monotonic()); self.assertEqual(catalog.snapshot(),old)
        release.set(); end=monotonic()+4
        while u.running and monotonic()<end: time.sleep(.01)
        self.assertFalse(u.running); self.assertIsNone(u.status()['error'])
        u.tick(catalog,monotonic(),['REF030'])
        self.assertIn('REF001',catalog); self.assertEqual(catalog['REF030'],old['REF030'])
        self.assertNotIn('REF001',old)
        self.assertIsNotNone(u.status()['last'])

    def test_background_failure_preserves_catalog(self):
        self.refresh(); catalog=HostCatalog(load_multi_hosts(self.path)); old=catalog.snapshot()
        def fetch(name): raise OSError('offline')
        u=HostUpdater(self.path,'auto',24,lambda x:None,fetch)
        self.assertTrue(u.request()); end=monotonic()+3
        while u.status()['running'] and monotonic()<end: time.sleep(.01)
        self.assertEqual(u.status()['error'],'offline')
        u.tick(catalog,monotonic()); self.assertEqual(catalog.snapshot(),old)
        self.assertGreater(u.next_at,monotonic()+3500)


class VoiceTests(unittest.TestCase):
    def test_compact_outer_silence_preserves_internal_pause(self):
        tone=struct.pack('<800h',*([1500]*800))
        pause=b'\0'*1600
        raw=b'\0'*4800+tone+pause+tone+b'\0'*6400
        trimmed=compact_pcm(raw)
        self.assertIn(tone+pause+tone,trimmed)
        self.assertEqual(trimmed[:480],b'\0'*480)
        self.assertEqual(len(trimmed)%320,0)
        self.assertLess(len(trimmed),len(raw)//2)

    def test_guards_alignment_and_phrase_tail(self):
        tone=struct.pack('<160h',*([1600]*160))
        short=compact_pcm(tone,30,30)
        long=compact_pcm(tone,30,120)
        self.assertEqual(short[:480],b'\0'*480)
        self.assertEqual(short[480:800],tone)
        self.assertGreaterEqual(len(long)-len(short),8*2*80)
        self.assertEqual(len(long)%320,0)

    def test_reject_empty_silent_and_malformed_pcm(self):
        for raw in (b'',b'a',b'\0'*3200):
            with self.assertRaises(ValueError): compact_pcm(raw)

    def test_compact_generator_sends_trimmed_aligned_pcm_to_encoder(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from d75gateway.voice_builder import generate
        args=SimpleNamespace(tts='tts',ffmpeg='ffmpeg',encoder='enc',voice='test',rate='+5%')
        tone=struct.pack('<800h',*([1500]*800))
        raw=b'\0'*4800+tone+b'\0'*6400
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            def fake_run(argv):
                if argv[0]=='tts': Path(argv[-1]).write_bytes(b'mp3')
                elif argv[0]=='ffmpeg': Path(argv[-1]).write_bytes(raw)
                else:
                    pcm=Path(argv[2]).read_bytes()
                    self.assertEqual(pcm,compact_pcm(raw))
                    Path(argv[3]).write_bytes(SILENCE*(len(pcm)//320))
            with patch('d75gateway.voice_builder.shutil.which',return_value='/fake'),patch('d75gateway.voice_builder.run',side_effect=fake_run):
                generate(args,root,{'0':'zero'})
                self.assertEqual((root/'0.dstar').stat().st_size,9*len(compact_pcm(raw))//320)
                # Existing cache from different spacing cannot silently be reused.
                args.edge_ms=10
                with self.assertRaisesRegex(ValueError,'different settings'): generate(args,root,{'0':'zero'})

    def test_optional_whole_identifier(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); src=root/'src'; src.mkdir()
            words=dict(WORDS, XLX002A=target_text('XLX002A'))
            for i,t in enumerate(words): (src/(t+'.dstar')).write_bytes(bytes([i])*9)
            package(src,root/'bank','zh_CN_female',words=words)
            bank=VoiceBank(root/'bank','zh_CN_female')
            packets,tokens=web_announcement(bank,'zh_CN_female','linked','XLX002A','full','N0CALL','C')
            self.assertEqual(tokens,['linked','XLX002A']); validate(packets)
            self.assertEqual(len(packets),84)
            _,fallback=web_announcement(bank,'zh_CN_female','linked','XLX003A','full','N0CALL','C')
            self.assertEqual(fallback,['linked','XLX','0','0','3','A'])


class WebNewTests(unittest.TestCase):
    def test_preview_queue_uses_selected_bank_not_saved_settings(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); write_synthetic_bank(root,'en_US',1); write_synthetic_bank(root,'zh_CN_female',70)
            en=VoiceBank(root,'en_US'); zh=VoiceBank(root,'zh_CN_female'); hosts={'XLX002':('dcs','127.0.0.1',30051)}
            logs=[]; web=WebControl(hosts,{'en_US':en,'zh_CN_female':zh},'en_US',None,'N0CALL',logs.append)
            store=LinkStateStore(None,'N0CALL','C',None,hosts,logs.append)
            sent=[]; s=WebSession(web,en,'N0CALL',sent.append,logs.append,hosts,store,AsyncIPv4Resolver(),False,False,'C')
            try:
                s.start(monotonic()); web.publish(store,s,monotonic(),True)
                web.enqueue({'action':'preview','voice_language':'zh_CN_female','voice_mode':'full'})
                s.receiving=True; web.process(store,s,monotonic()); self.assertFalse(s.queued)
                s.receiving=False; web.process(store,s,monotonic())
                expected=web_announcement(zh,'zh_CN_female','notlinked',None,'full','N0CALL','C')[0]
                self.assertEqual(s.queued[0],expected); self.assertIsNone(store.desired)
                self.assertEqual(web.settings['voice_language'],'en_US'); self.assertIsNone(s.link.sock)
                s.stop_audio()
                web.publish(store,None,monotonic(),True)
                with self.assertRaises(ValueError): web.enqueue({'action':'preview','voice_language':'zh_CN_female','voice_mode':'full'})
                with self.assertRaises(ValueError): web.enqueue({'action':'preview','voice_language':'zh_CN_female','voice_mode':'off'})
            finally: s.shutdown(monotonic())

    def test_authenticated_update_and_head(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); write_synthetic_bank(p,'en_US',1); b=VoiceBank(p,'en_US')
            hosts=HostCatalog({'REF030':('dplus','127.0.0.1',20001)})
            class U:
                def __init__(self): self.n=0; self.allow_download=True
                def request(self, callback=None): self.n+=1; return self.n==1
                def status(self): return dict(enabled=True,running=bool(self.n))
            u=U(); web=WebControl(hosts,{'en_US':b},'en_US',None,'N0CALL',lambda x:None,updater=u)
            token=secrets.token_urlsafe(32); server,thread=serve_web(web,'127.0.0.1',0,token)
            url='http://127.0.0.1:'+str(server.server_address[1]); h={'Authorization':'Bearer '+token,'Content-Type':'application/json'}
            try:
                with urlopen(Request(url+'/',method='HEAD'),timeout=3) as r:
                    self.assertEqual(r.status,200); self.assertEqual(r.read(),b''); self.assertGreater(int(r.headers['Content-Length']),0)
                body=b'{"action":"hosts_update"}'
                with self.assertRaises(HTTPError) as e: urlopen(Request(url+'/api/command',body,{'Content-Type':'application/json'}),timeout=3)
                self.assertEqual(e.exception.code,401); self.assertEqual(u.n,0)
                with urlopen(Request(url+'/api/command',body,h),timeout=3) as r: self.assertEqual(r.status,202)
                with self.assertRaises(HTTPError) as e: urlopen(Request(url+'/api/command',body,h),timeout=3)
                self.assertEqual(e.exception.code,400)
                with urlopen(Request(url+'/api/status',headers=h),timeout=3) as r:
                    self.assertTrue(json.load(r)['host_update']['running'])
            finally: server.shutdown(); server.server_close(); thread.join(2)


if __name__=='__main__': unittest.main()
