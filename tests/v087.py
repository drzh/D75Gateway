"""Live station and opaque Android bridge regression (no Android hardware)."""
import base64
import errno
import json
import socket
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs
from urllib.request import urlopen, Request

from d75gateway.android_transport import AndroidRadioTransport, AndroidStream
from d75gateway.android_preview import run
from d75gateway.mmdvm import EOT, frame, SILENCE, SYNC, make_header, crc16
from d75gateway.protocols.dplus import tx_header
from d75gateway.sessions.reflector import RefSession
from d75gateway.web.control import WebControl
from d75gateway.state import LinkStateStore
from tests.v082 import BASE, request, wait_for


class LiveStationTests(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.session = RefSession(None, 'N0CALL', self.sent.append, lambda _: None,
                                  {'REF030': '127.0.0.1'}, 'REF030C', True, False)
        self.session.link.target = 'REF030C'
        self.session.link.state = 'rw'
        self.session.link.send = lambda data, now: True
        self.session.link.tick = lambda *args, **kwargs: None
        self.store = LinkStateStore(None, 'N0CALL', 'C', 'REF030C', {}, lambda _:None)
        self.web = WebControl({}, {}, 'en_US', None, 'N0CALL', lambda _:None)

    def rx(self, sid=11, call='W1AW', target='REF030C', now=10):
        body = tx_header(make_header(call), target, call, 'B', sid)[17:56]
        body = body[:35] + b'TEST'
        self.session.network_dv(('header',sid,body), now)

    def test_rx_snapshot_fields_without_history(self):
        self.assertIsNone(self.session.history)
        self.rx()
        self.session.network_dv(('voice',11,(0,SILENCE+SYNC)), 10.02)
        self.session.network_dv(('voice',11,(0,SILENCE+SYNC)), 10.03) # duplicate
        self.rx(12, 'N1ABC', now=10.04)
        self.web.publish(self.store, self.session, 10.5, True)
        first=self.web.status()['current_station']
        self.assertEqual(first['callsign'],'W1AW')
        self.assertEqual(first['suffix'],'TEST')
        self.assertEqual(first['reflector'],'REF030C')
        self.assertEqual(first['destination'],'CQCQCQ')
        self.assertEqual(first['rpt2'],'REF030 C')
        self.assertEqual(first['elapsed_seconds'],.5)
        self.assertEqual(first['voice_frames'],1)
        self.session.network_dv(('voice',11,(1,SILENCE+SYNC)),10.51)
        self.assertEqual(first['voice_frames'],1) # detached snapshot
        self.session.network_dv(('end',11,2),10.52)
        for step in range(100): self.session.tick(10.52+step*.01)
        self.web.publish(self.store,self.session,11.6,True)
        self.assertIsNone(self.web.status()['current_station'])
        self.rx(13,'N1ABC',now=12)
        self.assertEqual(self.session.current_station(12)['callsign'],'N1ABC')

    def test_wrong_module_self_timeout_and_disconnect(self):
        self.rx(target='REF030A')
        self.rx(call='N0CALL')
        self.assertIsNone(self.session.current_station(10))
        self.rx()
        self.session.tick(11.1)
        self.assertIsNone(self.session.current_station(11.1))
        self.rx(now=12)
        self.session.state_change('waiting','REF030C',12.1)
        self.assertIsNone(self.session.current_station(12.1))
        self.web.publish(self.store,None,12.2,True)
        self.assertIsNone(self.web.status()['current_station'])

    def test_tx_local_call_no_invented_correspondent(self):
        packet=make_header('N0CALL');body=packet[3:-2][:35]+b'ABCD'
        self.session.feed(frame(0x10,body+crc16(body)),10)
        self.session.feed(frame(0x11,SILENCE+SYNC),10.02)
        current=self.session.current_station(10.1)
        self.assertEqual((current['direction'],current['callsign'],current['suffix'],current['destination'],current['voice_frames']),('TX','N0CALL','ABCD','CQCQCQ',1))
        self.session.feed(EOT,10.2)
        self.assertIsNone(self.session.current_station(10.2))
        self.session.enable_tx=False
        self.session.feed(make_header('N0CALL'),11)
        self.assertIsNone(self.session.current_station(11))

    def test_overrun_and_target_change(self):
        self.rx()
        for i in range(31): self.session.network_dv(('voice',11,(i%21,SILENCE+SYNC)),10+i*.02)
        self.assertIsNone(self.session.current_station(11))
        self.rx(now=12)
        self.session.link.target='REF030A'
        self.assertIsNone(self.session.current_station(12))


class Connection:
    def __init__(self):
        self.state=1;self.closed=False;self.chunks=[];self.writes=[];self.eof=False
    def connectState(self): return self.state
    def failure(self): return 'mock failure'
    def hasData(self): return bool(self.chunks) or self.eof or self.closed
    def readChunk(self): return base64.b64encode(self.chunks.pop(0)).decode() if self.chunks else ''
    def writeChunk(self, data): self.writes.append(base64.b64decode(data))
    def close(self): self.closed=True


class Bridge:
    def __init__(self): self.conn=Connection();self.stop=False;self.ready=True
    def isReady(self): return self.ready
    def isStopping(self): return self.stop
    def open(self, address): return self.conn
    def devicesJson(self): return json.dumps([{'name':'TH-D75','address':'00:11:22:33:44:55'}])


class AndroidTransportTests(unittest.TestCase):
    def test_partial_reads_eof_and_udp(self):
        bridge=Bridge();transport=AndroidRadioTransport(bridge)
        with transport.ownership('00:11:22:33:44:55'):
            with self.assertRaises(RuntimeError):
                with transport.ownership('00:11:22:33:44:55'): pass
            with transport.connect('00:11:22:33:44:55',lambda:False) as stream:
                bridge.conn.chunks=[b'\x00\xff\x80abc']
                with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp, socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sender:
                    udp.bind(('127.0.0.1',0));sender.sendto(b'x',udp.getsockname())
                    self.assertEqual(transport.readable(stream,udp,.02),[stream,udp])
                    self.assertEqual(stream.recv(2),b'\x00\xff')
                    self.assertEqual(stream.recv(4096),b'\x80abc')
                    udp.recv(1)
                    self.assertEqual(transport.readable(stream,udp,.002),[])
                    stream.sendall(b'\xe0\x03\x13');self.assertEqual(bridge.conn.writes,[EOT])
                    bridge.conn.eof=True
                    self.assertEqual(transport.readable(stream,None,.02),[stream])
                    self.assertEqual(stream.recv(4096),b'')
            self.assertTrue(bridge.conn.closed)
        self.assertEqual(transport.devices()[0]['name'],'TH-D75')

    def test_connect_cancellation_failure_timeout(self):
        for state,stop,reason in [(0,True,'cancelled'),(-1,False,'failed'),(0,False,'timed out')]:
            b=Bridge();b.conn.state=state;t=AndroidRadioTransport(b)
            with patch('d75gateway.android_transport.monotonic',side_effect=[0,11]):
                with self.assertRaisesRegex(OSError,reason):
                    with t.connect('00:11:22:33:44:55',lambda:stop): pass
            self.assertTrue(b.conn.closed)
        b=Bridge();b.ready=False
        with self.assertRaises(OSError): AndroidRadioTransport(b).validate()

    def test_native_write_errors_mapped(self):
        conn=Connection()
        with patch.object(conn,'writeChunk',side_effect=RuntimeError('native error')):
            with self.assertRaises(OSError): AndroidStream(conn).sendall(EOT)

    def test_preview_bootstrap_without_hardlinks(self):
        # Run the same managed HTTP/bootstrap/Echo path with Android's
        # application-private filesystem restriction on link().
        with patch('d75gateway.resource_setup.os.link',
                   side_effect=PermissionError(errno.EACCES, 'hard link denied')):
            self.test_preview_bootstrap_and_private_persistence()

    def test_preview_bootstrap_and_private_persistence(self):
        # Exercise the actual Python preview entry point over loopback.
        b=Bridge();ready=threading.Event();urls=[];errors=[]
        class UI:
            def ready(self, url): urls.append(url);ready.set()
        with tempfile.TemporaryDirectory() as folder:
            def work():
                try: run(folder,b,UI())
                except Exception as exc: errors.append(exc);ready.set()
            th=threading.Thread(target=work);th.start()
            try:
                self.assertTrue(ready.wait(8));self.assertFalse(errors)
                parsed=urlsplit(urls[0]);url='http://'+parsed.netloc
                self.assertEqual(parsed.hostname,'127.0.0.1')
                args=parse_qs(parsed.fragment);self.assertEqual(args['page'],['settings'])
                req=Request(url+'/api/bootstrap',data=json.dumps({'ticket':args['ticket'][0]}).encode(),headers={'Origin':url,'Content-Type':'application/json'})
                token=json.load(urlopen(req,timeout=5))['token']
                req=Request(url+'/api/status',headers={'Authorization':'Bearer '+token})
                status=json.load(urlopen(req,timeout=5));self.assertIsNone(status['current_station']);self.assertEqual(status['managed']['phase'],'stopped')
                self.assertEqual(request(url,token,'/api/config',dict(BASE,hosts_offline=True,history_enabled=False))[0],200)
                self.assertEqual(request(url,token,'/api/settings',{'voice_mode':'off','ui_language':'en_US'})[0],200)
                self.assertEqual(request(url,token,'/api/lifecycle',{'action':'start'})[0],202)
                wait_for(lambda:request(url,token)[1]['bluetooth'])
                # Real shared local Echo through the Android bridge contract.
                echo=make_header('N0CALL');body=echo[3:-2];body=body[:19]+b'       E'+body[27:]
                b.conn.chunks.append(frame(0x10,body+crc16(body))+frame(0x11,SILENCE+SYNC)+EOT)
                wait_for(lambda:len(b.conn.writes)>=3)
                self.assertEqual(b.conn.writes,[make_header('N0CALL'),frame(0x11,SILENCE+SYNC),EOT])
                self.assertIsNone(request(url,token)[1]['current_station'])
                self.assertEqual(request(url,token,'/api/lifecycle',{'action':'stop'})[0],202)
                wait_for(lambda:request(url,token)[1]['managed']['phase']=='stopped')
                self.assertTrue(b.conn.closed)
            finally:
                b.stop=True;th.join(8)
            self.assertFalse(th.is_alive());self.assertFalse(errors)
