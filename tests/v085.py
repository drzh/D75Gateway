"""Reflector selection catalog contracts; no public radio or external network."""
import json
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from d75gateway.host_update import HostCatalog
from d75gateway.web.control import WebControl
from d75gateway.web.server import serve_web, render_dashboard


class ReflectorPickerTests(unittest.TestCase):
    def setUp(self):
        self.hosts = HostCatalog({'REF{:03d}'.format(n): ('dplus', 'example.invalid', 20001) for n in range(1, 100)})
        self.hosts.replace(dict(self.hosts.snapshot(), XLX002=('dcs', 'custom.invalid', 30051),
                                DCS002=('dcs', 'example.invalid', 30051), XRF002=('dextra', 'example.invalid', 30001)))
        self.web = WebControl(self.hosts, {}, 'en_US', None, 'N0CALL', lambda _: None)
        self.token = 'testtoken' * 4
        server, thread = serve_web(self.web, '127.0.0.1', 0, self.token)
        self.addCleanup(thread.join, 3)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.base = 'http://127.0.0.1:{}'.format(server.server_port)

    def get(self, path, authenticated=True):
        headers = {'Authorization': 'Bearer ' + self.token} if authenticated else {}
        with urlopen(Request(self.base + path, headers=headers), timeout=3) as response:
            return json.load(response)

    def test_catalog_case_numeric_and_custom_protocol(self):
        result = self.get('/api/hosts?q=002')
        self.assertEqual([row['name'] for row in result['hosts']], ['DCS002', 'REF002', 'XLX002', 'XRF002'])
        self.assertEqual(self.get('/api/hosts?q=xlx002')['hosts'], [dict(name='XLX002', protocol='dcs')])
        self.assertEqual(self.get('/api/hosts?q=ref002c')['hosts'], [dict(name='REF002', protocol='dplus')])
        self.assertEqual(self.web.commands.qsize(), 0)

    def test_pagination_and_unauthorized(self):
        first = self.get('/api/hosts?offset=0')
        second = self.get('/api/hosts?offset=80')
        self.assertEqual(first['total'], 102)
        self.assertEqual(len(first['hosts']), 80)
        self.assertEqual(len(second['hosts']), 22)
        self.assertFalse(set(r['name'] for r in first['hosts']) & set(r['name'] for r in second['hosts']))
        with self.assertRaises(HTTPError) as err:
            self.get('/api/hosts', authenticated=False)
        self.assertEqual(err.exception.code, 401)
        err.exception.close()

    def test_same_size_catalog_change_invalidates_candidates(self):
        before = self.get('/api/status')
        updated = self.hosts.snapshot()
        del updated['XLX002']
        updated['XLX777'] = ('dextra', 'other.invalid', 30001)
        self.hosts.replace(updated)
        after = self.get('/api/status')
        self.assertEqual(before['host_count'], after['host_count'])
        self.assertNotEqual(before['host_revision'], after['host_revision'])
        self.assertEqual(after['host_revision'], self.get('/api/status')['host_revision'])
        self.assertEqual(self.get('/api/hosts?q=xlx')['hosts'], [dict(name='XLX777', protocol='dextra')])
        updated['XLX777'] = ('dcs', 'other.invalid', 30051)
        self.hosts.replace(updated)
        self.assertNotEqual(after['host_revision'], self.get('/api/status')['host_revision'])

    def test_asset_is_inlined_and_legacy_datalist_removed(self):
        html = render_dashboard()
        self.assertNotIn('@@REFLECTOR_COMBO.JS@@', html)
        self.assertNotIn('<datalist', html)
        self.assertIn("['dest','favtarget','stationTarget']", html)
        self.assertIn('const ReflectorPicker', html)


if __name__ == '__main__':
    unittest.main()
