"""Demo isolation, virtual timing, RX boundaries and Android route recovery."""
import base64
import json
from http.client import HTTPConnection
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from d75gateway.android_transport import AndroidRadioTransport
from d75gateway.demo import Demo, SCENARIOS
from d75gateway.rx_audio import Monitor, TestTone
from d75gateway.web.control import WebControl
from d75gateway.web.server import serve_web


class DemoTests(unittest.TestCase):
    def setUp(self):
        self.d = Demo(True)
        self.addCleanup(self.d.audio.close)

    def test_no_live_transports(self):
        with patch('socket.socket', side_effect=AssertionError('live socket')), \
             patch('socket.getaddrinfo', side_effect=AssertionError('DNS')):
            for name in SCENARIOS:
                self.d.demo_api('scenario', {'name': name})
                self.d.advance(28000)
                self.assertEqual(self.d.status()['activity'], 'idle')
            self.assertIsNone(self.d.path)
            self.assertIsNone(self.d.history)

    def test_qso(self):
        d = self.d
        d.demo_api('scenario', {'name': 'qso'})
        for ms, direction, call in [(400, 'rx', 'N0CALL'), (9000, 'tx', 'N0DEMO'), (9000, 'rx', 'N0XYZ')]:
            d.advance(ms)
            self.assertEqual(d.status()['activity'], direction)
            self.assertEqual(d.status()['current_station']['callsign'], call)
        self.assertGreater(d.radio.frames, 300)
        self.assertGreater(d.session.link.frames, 300)

    def test_commands_and_cancel(self):
        d = self.d
        key = d.enqueue(dict(action='link', target='XLX002A'))['task_id']
        d.advance(100)
        self.assertIsNone(d.status()['target'])
        d.advance(500)
        self.assertEqual(d.tasks.get(key)['state'], 'completed')
        d.event(dict(event='rx_start', duration_seconds=45))
        keys = [d.enqueue(dict(action='info'))['task_id'] for _ in range(8)]
        with self.assertRaises(ValueError):
            d.enqueue(dict(action='info'))
        d.event(dict(event='cancel',task_id=keys[1]))
        d.advance(31000)
        self.assertEqual(d.tasks.get(keys[1])['state'], 'cancelled')
        self.assertEqual(d.tasks.get(keys[0])['state'], 'timeout')
        self.assertEqual(d.status()['activity'], 'rx')
        d.demo_api('stop', {})
        self.assertFalse(d.status()['bluetooth'])
        self.assertFalse(d.demo_api('reset', {})['tasks'])

    def test_setup(self):
        d = self.d
        d.demo_api('scenario',dict(name='first-setup'))
        self.assertFalse(d.status()['managed']['configured'])
        d.save_configuration(dict(callsign='N0DEMO',address=d.devices()['devices'][0]['address'],
                                  reflector='REF030C',enable_tx=False))
        d.lifecycle(dict(action='start'))
        d.advance(800)
        self.assertEqual(d.status()['target'],'REF030C')

    def test_http(self):
        for control in (self.d, WebControl({}, {}, 'en_US', None, 'N0TEST', print)):
            server, worker = serve_web(control, '127.0.0.1', 0, 'x'*40)
            try:
                def request(path, expected=200, body=None, auth=True):
                    connection = HTTPConnection('127.0.0.1', server.server_port, timeout=3)
                    headers = {'Content-Type':'application/json'}
                    if auth:
                        headers['Authorization'] = 'Bearer ' + 'x'*40
                    connection.request('GET' if body is None else 'POST', '/api/'+path,
                                       None if body is None else json.dumps(body), headers)
                    response = connection.getresponse()
                    data = json.loads(response.read())
                    connection.close()
                    self.assertEqual(response.status, expected, data)
                    return data
                if control is not self.d:
                    request('demo/v1/status',404)
                    request('demo/v1/event',404,dict(event='tx_start'))
                    continue
                request('demo/v1/status',401,auth=False)
                request('audio/read',401,{},False)
                request('demo/v1/event',401,dict(event='tx_start'),False)
                request('demo/v1/advance',400,dict(ms=-1))
                request('demo/v1/event',400,dict(event='rx_start',callsign='<test>'))
                request('demo/v1/event',body=dict(event='rx_start',reflector='XLX002A'))
                result=request('demo/v1/advance',body=dict(ms=500))
                self.assertEqual(result['target'],'XLX002A')
                self.assertEqual(request('status')['activity'],'rx')
                self.assertTrue(request('audio/control',body=dict(enabled=True))['enabled'])
                request('audio/control',400,dict(volume=200))
                request('demo/v1/advance',body=dict(ms=100))
                time.sleep(.08)
                self.assertTrue(request('audio/read',body={})['pcm'])
                request('demo/v1/event',body=dict(event='rx_stop'))
                self.assertFalse(request('audio/read',body={})['pcm'])
            finally:
                server.shutdown()
                server.server_close()
                worker.join(2)

    def test_monitor(self):
        d = self.d
        self.assertFalse(d.audio.enabled)
        with self.assertRaises(ValueError):
            Monitor().configure(dict(enabled=True))
        d.audio.configure(dict(enabled=True))
        d.event(dict(event='tx_start'))
        d.advance(500)
        self.assertFalse(d.audio.input or d.audio.output)
        d.event(dict(event='rx_start'))
        d.advance(2000)
        time.sleep(.08)
        pcm=base64.b64decode(d.audio.read()['pcm'])
        self.assertTrue(0 < len(pcm) <= 3200)
        self.assertTrue(d.audio.dropped)
        d.audio.configure(dict(enabled=False))
        self.assertFalse(d.audio.read()['pcm'])

    def test_android_audio(self):
        bridge = Mock()
        m = Monitor(TestTone, bridge)
        m.configure(dict(enabled=True, volume=34))
        m.offer(bytes(9))
        time.sleep(.08)
        m.close()
        self.assertEqual(bridge.playAudio.call_args[0][1],34)
        self.assertTrue(bridge.flushAudio.called)

    def test_network_recovery(self):
        d = self.d
        d.event(dict(event='rx_start'))
        s = d.session
        s.link.fail = Mock()
        adapter = AndroidRadioTransport(SimpleNamespace(networkChanged=Mock(side_effect=[True,False,False,True,False])))
        adapter.network_tick(s, 0)
        adapter.network_tick(s, 2)
        s.link.fail.assert_not_called()
        d.event(dict(event='rx_stop'))
        adapter.network_tick(s, 3)
        s.link.fail.assert_called_once()
        adapter.network_tick(s, 4)
        s.link.unlink(d.now)
        adapter.network_tick(s, 6)
        s.link.fail.assert_called_once()
