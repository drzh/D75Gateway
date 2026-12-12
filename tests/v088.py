"""Android service management and one-use view reattachment (no Android SDK)."""
import json
import tempfile
import threading
import unittest
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from d75gateway.android_preview import run_service, DashboardSession
from tests.v087 import Bridge
from tests.v082 import BASE, request, wait_for


class ServiceSessionTests(unittest.TestCase):
    def test_service_reopens_views_and_stops_radio(self):
        bridge = Bridge()
        ready = threading.Event()
        handles, errors = [], []
        class UI:
            def sessionReady(self, value):
                handles.append(value)
                ready.set()
        with tempfile.TemporaryDirectory() as folder:
            def work():
                try:
                    run_service(folder, bridge, UI())
                except Exception as exc:
                    errors.append(exc)
                    ready.set()
            thread = threading.Thread(target=work)
            thread.start()
            try:
                self.assertTrue(ready.wait(8))
                self.assertFalse(errors)
                handle = handles[0]
                def bootstrap(view):
                    parts = urlsplit(view)
                    self.assertEqual(parts.hostname, '127.0.0.1')
                    origin = '{}://{}'.format(parts.scheme, parts.netloc)
                    ticket = parse_qs(parts.fragment)['ticket'][0]
                    req = Request(origin+'/api/bootstrap', data=json.dumps({'ticket':ticket}).encode(),
                                  headers={'Origin':origin,'Content-Type':'application/json'})
                    with urlopen(req, timeout=5) as response:
                        return origin, json.load(response)['token']
                first = handle.dashboard_url()
                origin, token = bootstrap(first)
                self.assertEqual(request(origin, token)[1]['managed']['phase'], 'stopped')
                self.assertEqual(request(origin, token, '/api/config', dict(BASE, hosts_offline=True, history_enabled=False))[0], 200)
                self.assertEqual(request(origin, token, '/api/settings', {'voice_mode':'off'})[0], 200)
                self.assertEqual(request(origin, token, '/api/lifecycle', {'action':'start'})[0], 202)
                wait_for(lambda: request(origin,token)[1]['bluetooth'])
                second = handle.dashboard_url()
                self.assertNotEqual(first, second)
                self.assertNotEqual(urlsplit(first).query,urlsplit(second).query)
                self.assertEqual(bootstrap(second), (origin, token))
                self.assertTrue(request(origin,token)[1]['bluetooth'])
                self.assertFalse(bridge.conn.closed)
                with self.assertRaises(HTTPError):
                    bootstrap(first)
            finally:
                bridge.stop = True
                thread.join(8)
            self.assertFalse(thread.is_alive())
            self.assertFalse(errors)
            self.assertTrue(bridge.conn.closed)
            with self.assertRaises(RuntimeError):
                handle.dashboard_url()

    def test_stop_invalidates_handle_before_issuing_ticket(self):
        bridge = Bridge()
        bridge.stop = True
        handle = DashboardSession(None, 'http://127.0.0.1:10000', bridge)
        with self.assertRaises(RuntimeError):
            handle.dashboard_url()
        bridge.stop = False
        handle.close()
        with self.assertRaises(RuntimeError):
            handle.dashboard_url()
