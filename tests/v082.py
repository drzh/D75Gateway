"""Managed lifecycle, private setup, diagnostics and voice migration tests."""
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
import json
import socket
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from d75gateway import config, runner
from d75gateway.audio import VOICE_LANGS
from d75gateway.bluetooth_devices import connection_hint
from d75gateway.controller import ManagedController
from d75gateway.managed_app import application
from d75gateway.mmdvm import SILENCE, SYNC, NULL_SLOW, make_header
from d75gateway.network_metrics import NetworkMetrics
from d75gateway.sessions.reflector import RefSession
from d75gateway.web.control import WebControl, web_atomic_json

BASE = dict(callsign='N0CALL', address='00:11:22:33:44:55', reflector='', enable_tx=False)


def wait_for(fn, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = fn()
        if value:
            return value
        time.sleep(.02)
    raise AssertionError('Timed out waiting for expected state')


def request(url, token=None, path='/api/status', body=None, origin=None):
    headers = {}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if origin:
        headers['Origin'] = origin
    raw = None
    if body is not None:
        headers['Content-Type'] = 'application/json'
        raw = json.dumps(body).encode()
    try:
        with urlopen(Request(url+path, data=raw, headers=headers), timeout=5) as response:
            return response.status, json.load(response)
    except HTTPError as exc:
        with exc:
            return exc.code, json.load(exc)


@contextmanager
def fake_radio():
    """Actual socketpair I/O, no Bluetooth adapter, network reflector or RF."""
    peers = []
    class Radio:
        def __init__(self):
            self.sock, peer = socket.socketpair()
            peers.append(peer)
        def __enter__(self): return self
        def __exit__(self, *_): self.sock.close()
        def connect(self, address): assert address[1] == 2
        def settimeout(self, n): self.sock.settimeout(n)
        def recv(self, n): return self.sock.recv(n)
        def sendall(self, data): return self.sock.sendall(data)
        def fileno(self): return self.sock.fileno()
    api = SimpleNamespace(AF_BLUETOOTH=31, SOCK_STREAM=1, BTPROTO_RFCOMM=3, socket=lambda *_:Radio())
    try:
        with patch.object(runner, 'socket', api), patch.object(runner, 'ensure_stopped'), patch.object(runner, 'require_rfcomm'):
            yield peers
    finally:
        for peer in peers: peer.close()


class ConfigTests(unittest.TestCase):
    def test_legacy_config_migrates_without_changing_tx_permission(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'config.local.json'; web_atomic_json(path, BASE)
            cfg=config.load(path)
            self.assertFalse(cfg['enable_tx']); self.assertEqual(cfg['hosts_hours'],24)
            self.assertTrue(cfg['restore_link']); self.assertEqual(cfg['history_days'],90)
            args=config.arguments(Path(folder),cfg)
            self.assertNotIn('--enable-tx',args); self.assertIn('--state-file',args)
            new=config.validate(dict(cfg, restore_link=False, history_enabled=False, hosts_offline=True))
            args=config.arguments(Path(folder),new)
            self.assertNotIn('--state-file',args); self.assertIn('--no-history',args); self.assertIn('--hosts-offline',args)
            self.assertIn('--enable-tx',config.arguments(Path(folder),dict(new,enable_tx=True)))

    def test_invalid_configuration_is_rejected(self):
        for invalid in (dict(callsign='BAD CALL'),dict(address='abc'),dict(reflector='REF123'),dict(enable_tx=1),dict(history_days=-1),dict(hosts_hours=721),dict(auto_connect='yes'),dict(secret='x')):
            with self.assertRaises(ValueError): config.validate(dict(BASE,**invalid))

    def test_corrupt_config_backup_on_deliberate_save(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'config.local.json'; path.write_text('{broken',encoding='utf-8')
            c=ManagedController(folder)
            try:
                self.assertFalse(c.configuration()['configured'])
                self.assertEqual(path.read_text(),'{broken')
                c.save_configuration(BASE)
                self.assertEqual(config.load(path)['callsign'],'N0CALL')
                self.assertEqual(next(Path(folder).glob('config.local.*.bak')).read_text(),'{broken')
            finally: c.close()

    def test_legacy_mandarin_migration_and_new_choices(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'web.json'
            old=WebControl({}, {'en_US':object(),'zh_CN_female':object(),'zh_CN_male':object()}, 'en_US',path,'N0CALL',lambda _:None)
            web_atomic_json(path,dict(old.settings,voice_language='zh_CN'))
            new=WebControl({},old.banks,'en_US',path,'N0CALL',lambda _:None)
            self.assertEqual(new.voice()[0],'zh_CN_female')
            self.assertEqual(json.loads(path.read_text())['voice_language'],'zh_CN_female')
            self.assertEqual(set(VOICE_LANGS),{'en_US','en_GB','zh_CN_female','zh_CN_male'})
            with self.assertRaises(ValueError): new.change_settings(dict(voice_language='zh_CN'))


class ManagedTests(unittest.TestCase):
    def test_authentication_setup_ticket_and_offline_status(self):
        with tempfile.TemporaryDirectory() as folder, application(folder,0) as (c,url,token):
            self.assertEqual(request(url)[0],401)
            status=request(url,token)[1]
            self.assertFalse(status['managed']['configured']); self.assertFalse(status['bluetooth'])
            self.assertEqual(status['host_count'],3010); self.assertEqual(len(status['available_voices']),4)
            self.assertEqual(request(url,token,'/api/lifecycle',{'action':'start'})[0],400)
            self.assertEqual(request(url,token,'/api/config',BASE,origin='http://other.invalid')[0],403)
            ticket=c.issue_ticket()
            self.assertEqual(request(url,None,'/api/bootstrap',dict(ticket=ticket),origin='http://other.invalid')[0],403)
            self.assertEqual(request(url,None,'/api/bootstrap',dict(ticket=ticket),origin=url),(200,dict(token=token)))
            self.assertEqual(request(url,None,'/api/bootstrap',dict(ticket=ticket),origin=url)[0],401)
            self.assertEqual(request(url,token,'/api/config',BASE)[0],200)
            self.assertTrue(request(url,token,'/api/config')[1]['configured'])
            self.assertEqual(request(url,token,'/api/settings',dict(voice_language='zh_CN_male'))[0],200)
            self.assertEqual(request(url,token)[1]['effective_voice'],'zh_CN_male')
            self.assertEqual(request(url,token,'/api/command',dict(action='link',target='REF030C'))[0],400)
            self.assertTrue((Path(folder)/'config.local.json').exists())

    def test_real_runner_managed_lifecycle_and_listener_reuse(self):
        with tempfile.TemporaryDirectory() as folder, fake_radio() as peers, application(folder,0) as (c,url,token):
            cfg=dict(BASE, hosts_offline=True)
            self.assertEqual(request(url,token,'/api/config',cfg)[0],200)
            for n in range(2):
                self.assertEqual(request(url,token,'/api/lifecycle',dict(action='start'))[0],202)
                def connected():
                    s=request(url,token)[1]
                    return s if s['bluetooth'] else None
                status=wait_for(connected)
                self.assertEqual(status['managed']['phase'],'running'); self.assertFalse(status['tx_allowed'])
                self.assertEqual(status['network_metrics']['rx_frames'],0)
                self.assertEqual(request(url,token,'/api/config',cfg)[0],400)
                self.assertEqual(request(url,token,'/api/lifecycle',dict(action='start'))[0],400)
                self.assertEqual(request(url,token,'/api/lifecycle',dict(action='stop'))[0],202)
                wait_for(lambda: c.configuration()['phase']=='stopped')
                status=request(url,token)[1]; self.assertFalse(status['bluetooth']); self.assertEqual(status['uptime'],0)
                self.assertTrue(status['history']['available']); self.assertEqual(request(url,token,'/api/history')[0],200)
            self.assertEqual(len(peers),2)

    def test_worker_failure_releases_lifecycle(self):
        def fail(*args,**kwargs): raise RuntimeError('Simulated radio failure')
        with tempfile.TemporaryDirectory() as folder:
            c=ManagedController(folder,run=fail)
            try:
                c.save_configuration(BASE); c.start()
                wait_for(lambda:c.configuration()['phase']=='stopped')
                self.assertIn('Simulated radio failure',c.configuration()['error'])
                c.save_configuration(dict(BASE,reflector='XLX002A'))
            finally:c.close()

    def test_duplicate_instance_protection(self):
        with tempfile.TemporaryDirectory() as folder, application(folder,0):
            with self.assertRaises(OSError):
                with application(folder,0): self.fail('Second instance unexpectedly started')

    def test_system_monitor_populates_samples(self):
        with tempfile.TemporaryDirectory() as folder:
            c=ManagedController(folder)
            try:
                s=wait_for(lambda: c.monitor.status() if c.monitor.status().get('os') else None)
                self.assertTrue(s['os']); self.assertIn('disk_free',s); self.assertIn('process_memory',s)
                self.assertGreaterEqual(len(s['samples']),1)
            finally:c.close()


class MetricTests(unittest.TestCase):
    def test_sequence_wrap_gap_duplicates_and_ambiguous_jump(self):
        m=NetworkMetrics(); m.voice_received(20,0,0); m.voice_received(0,0,.02)
        m.voice_received(2,1,.06); m.voice_received(2,20,.061); m.voice_received(12,9,.07)
        m.buffered(5); m.played_frame(.10); m.played_frame(.12); m.underrun(); m.underrun()
        data=m.snapshot(1,2)
        self.assertEqual(data['rx_frames'],5); self.assertEqual(data['accepted_frames'],3)
        self.assertEqual(data['missing_frames'],1); self.assertEqual(data['duplicate_candidates'],1)
        self.assertEqual(data['ambiguous_sequence_frames'],1); self.assertEqual(data['estimated_loss_pct'],25)
        self.assertEqual(data['underruns'],1); self.assertEqual(data['frame_interval_ms'],20)
        self.assertEqual(data['peak_buffer_depth'],5); self.assertIsNone(data['keepalive_rtt_ms'])

    def test_session_metrics_count_concealed_gaps_and_overrun_without_timing_changes(self):
        sent,logs=[],[]; m=NetworkMetrics()
        s=RefSession(None,'N0CALL',sent.append,logs.append,{})
        s.metrics=m; s.link.target,s.link.state='REF001C','rw'; s.link.tick=lambda *a,**kw:None
        hdr=bytearray(make_header('W1AW')[3:-2]); hdr[3:11]=b'REF001 C'
        s.network_dv(('header',1,bytes(hdr)),1.)
        s.network_dv(('voice',1,(0,SILENCE+SYNC)),1.02)
        s.network_dv(('voice',1,(2,SILENCE+NULL_SLOW)),1.06)
        s.network_dv(('voice',1,(2,SILENCE+NULL_SLOW)),1.061)
        self.assertEqual(m.missing,1); self.assertEqual(len(s.rx_buf),3); self.assertEqual(m.duplicates,1)
        for i in range(3,34):
            s.network_dv(('voice',1,(i%21,SILENCE+NULL_SLOW)),1.06+i*.02)
        self.assertEqual(m.overruns,1); self.assertIsNone(s.rx_id)

    def test_radio_connection_error_hints(self):
        class Error(OSError): pass
        e=Error(); e.winerror=10050
        self.assertIn('WSL',connection_hint(e)); e.winerror=10051
        self.assertIn('pair',connection_hint(e)); e.winerror=12345
        self.assertIsNone(connection_hint(e))


if __name__=='__main__': unittest.main()
