"""Compact UI, ordered favorites and local history exports; no public services."""
import json
from pathlib import Path
import tempfile
import time
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from d75gateway.history import HistoryStore, HistoryReader, SessionHistory, adif_export
from d75gateway.web.control import WebControl
from d75gateway.web.server import serve_web, render_dashboard


class FavoriteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'web.json'
        self.initial = [{'target': 'XLX002A', 'note': 'One', 'group': 'A'},
                        {'target': 'REF030C', 'note': 'Two', 'group': 'B'},
                        {'target': 'REF001C', 'note': 'Three', 'group': 'A'}]
        self.web = self.open()
        self.web.change_settings({'favorites': self.initial})

    def open(self):
        return WebControl({}, {}, 'en_US', self.path, 'N0CALL', lambda _: None)

    def test_legacy_order_and_restart(self):
        # Existing schema-1 JSON already has an ordered array; no destructive migration.
        self.assertEqual(self.open().settings['favorites'], self.initial)
        order = self.initial[::-1]
        result = self.web.change_settings({'favorites': order, 'favorites_expected': self.initial})
        self.assertTrue(result['saved'])
        self.assertEqual(result['settings']['favorites'], order)
        self.assertEqual(self.open().settings['favorites'], order)
        self.assertNotIn('favorites_expected', json.loads(self.path.read_text(encoding='utf-8')))

    def test_stale_reorder_cannot_overwrite_new_notes_or_members(self):
        updated = [dict(self.initial[0], note='Updated'), *self.initial[1:]]
        self.web.change_settings({'favorites': updated})
        with self.assertRaisesRegex(ValueError, 'Favorites changed'):
            self.web.change_settings({'favorites': self.initial[::-1], 'favorites_expected': self.initial})
        self.assertEqual(self.open().settings['favorites'], updated)

    def test_invalid_order_preserves_existing_file(self):
        before = self.path.read_bytes()
        with self.assertRaises(ValueError):
            self.web.change_settings({'favorites': [self.initial[0]] * 2, 'favorites_expected': self.initial})
        with self.assertRaises(ValueError):
            self.web.change_settings({'favorites_expected': self.initial})
        self.assertEqual(self.path.read_bytes(), before)

    def test_authenticated_max_size_favorites_and_conflict(self):
        token = 'testtoken' * 4
        server, thread = serve_web(self.web, '127.0.0.1', 0, token)
        self.addCleanup(thread.join, 3)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = 'http://127.0.0.1:{}/api/settings'.format(server.server_port)
        def post(data, authorized=True):
            req = Request(url, json.dumps(data, ensure_ascii=False).encode('utf-8'),
                          {'Content-Type': 'application/json', **({'Authorization': 'Bearer ' + token} if authorized else {})})
            with urlopen(req, timeout=3) as response:
                return json.load(response)
        large = [dict(target='REF{:03d}A'.format(i), note='中'*80, group='文'*40) for i in range(100)]
        self.web.change_settings({'favorites': large})
        request = {'favorites': large[::-1], 'favorites_expected': large}
        self.assertGreater(len(json.dumps(request, ensure_ascii=False).encode('utf-8')), 32768)
        with self.assertRaises(HTTPError) as ctx:
            post(request, False)
        self.assertEqual(ctx.exception.code, 401); ctx.exception.close()
        self.assertEqual(post(request)['settings']['favorites'], large[::-1])
        with self.assertRaises(HTTPError) as ctx:
            post(request)
        self.assertEqual(ctx.exception.code, 400); ctx.exception.close()
        self.assertEqual(self.open().settings['favorites'], large[::-1])


class HistoryExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'history.sqlite3'
        self.db = HistoryStore(self.path, retention_days=0)
        self.addCleanup(self.db.close)
        self.tracker = SessionHistory(self.db, clock=lambda: 1704067199)
        for direction, call in [('RX','W1AW'), ('TX','N0CALL'), ('RX','UNKNOWN')]:
            self.tracker.begin(direction, call, 'REF030C', 'dplus', 10)
            self.tracker.voice(direction)
            self.tracker.end(direction, 12, 'end')
        for state, target in [('rw','REF030C'), ('waiting','REF030C'), ('ro','REF030C'), ('rw','XLX002A')]:
            self.tracker.link_state(state, target, 'dplus')
        deadline = time.monotonic() + 3
        while self.db.queue.unfinished_tasks and time.monotonic() < deadline:
            time.sleep(.01)
        self.assertEqual(self.db.queue.unfinished_tasks, 0)

    def test_adif_utc_and_no_unknown_or_tx_correspondent(self):
        result = adif_export(self.db.page({})['rows'])
        self.assertEqual(result.count('<EOR>'), 1)
        for part in ('<CALL:4>W1AW','<QSO_DATE:8>20231231','<TIME_ON:6>235959',
                     '<QSO_DATE_OFF:8>20240101','<TIME_OFF:6>000001','<MODE:12>DIGITALVOICE',
                     '<SUBMODE:5>DSTAR','<SWL:1>Y','not a confirmed QSO'):
            self.assertIn(part, result)
        self.assertNotIn('N0CALL', result)
        self.assertNotIn('UNKNOWN', result)
        self.assertNotIn('<FREQ:', result)
        self.assertNotIn('<BAND:', result)
        result.encode('ascii')

    def test_favorite_counts_use_successful_links_only(self):
        counts = {row['target']: row['count'] for row in self.db.favorite_activity(['REF030C','XLX002A','REF999A'])}
        self.assertEqual(counts, {'REF030C':2,'XLX002A':1})
        self.assertEqual(HistoryReader(self.path, 0).favorite_activity(['REF030C'])[0]['count'], 2)
        with self.assertRaises(ValueError): self.db.favorite_activity(['INVALID'])
        with self.assertRaises(ValueError): self.db.favorite_activity(['REF030C']*101)

    def test_adif_and_activity_http(self):
        token = 'testtoken' * 4
        web = WebControl({}, {}, 'en_US', None, 'N0CALL', lambda _: None, history=self.db)
        server, thread = serve_web(web, '127.0.0.1', 0, token)
        self.addCleanup(thread.join, 3)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:{}'.format(server.server_port)
        def get(path, authorized=True):
            return urlopen(Request(base+path, headers={'Authorization':'Bearer '+token} if authorized else {}), timeout=3)
        with get('/api/history/export?format=adi&callsign=W1AW') as response:
            self.assertIn('d75gateway-history.adi', response.headers['Content-Disposition'])
            self.assertEqual(response.headers['X-History-Truncated'], 'false')
            self.assertIn('<CALL:4>W1AW', response.read().decode('ascii'))
        with self.assertRaises(HTTPError) as ctx: get('/api/history/export?format=adi&direction=TX')
        self.assertEqual(ctx.exception.code, 400); ctx.exception.close()
        with self.assertRaises(HTTPError) as ctx: get('/api/history/recent?favorites=REF030C', False)
        self.assertEqual(ctx.exception.code, 401); ctx.exception.close()
        with get('/api/history/recent?favorites=REF030C') as response:
            self.assertEqual(json.load(response)['favorites'][0]['count'], 2)

    def test_all_inlined_assets_present(self):
        html = render_dashboard()
        for marker in ('@@I18N.JS@@','@@FAVORITES.JS@@','@@DASHBOARD.JS@@'):
            self.assertNotIn(marker, html)
        self.assertIn('function moveFavorite', html)
        self.assertIn('id="density"', html)
        self.assertIn('id="qAdif"', html)


if __name__ == '__main__':
    unittest.main()
