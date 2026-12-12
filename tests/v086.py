"""Language persistence, authenticated setup and platform-neutral radio ownership."""
from contextlib import contextmanager
import json
from pathlib import Path
import select
import socket
import tempfile
import unittest
from unittest.mock import patch
from urllib.request import urlopen

from d75gateway import runner
from d75gateway.controller import ManagedController
from d75gateway.managed_app import application
from d75gateway.radio_transport import RadioTransport
from d75gateway.web.control import WebControl, web_atomic_json
from tests.v082 import BASE, request, wait_for


class LanguageTests(unittest.TestCase):
    def test_default_setup_login_and_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            with application(folder, 0) as (c, url, token):
                self.assertEqual(c.status()['settings']['ui_language'], 'zh_CN')
                self.assertIn('data-ui-language="zh_CN"', urlopen(url, timeout=5).read().decode())
                self.assertEqual(request(url, None, '/api/settings', {'ui_language':'en_US'})[0], 401)
                self.assertEqual(request(url, token, '/api/settings', {'ui_language':'en_US'}, origin='http://other.invalid')[0],403)
                self.assertEqual(request(url, token, '/api/settings', {'ui_language':'fr_FR'})[0],400)
                self.assertEqual(request(url, token, '/api/settings', {'voice_language':'en_GB'})[0],400)
                code, result = request(url, token, '/api/settings', {'ui_language':'en_US'})
                self.assertEqual(code,200); self.assertTrue(result['saved'])
                self.assertFalse(c.configuration()['configured'])
                self.assertIn('data-ui-language="en_US"',urlopen(url,timeout=5).read().decode())
            with application(folder, 0) as (c, url, token):
                self.assertEqual(c.status()['settings']['ui_language'],'en_US')
                c.save_configuration(BASE)
                c.change_settings({'voice_language':'zh_CN_male','favorites':[{'target':'XLX002A','note':'Example'}]})
                self.assertEqual(c.status()['settings']['ui_language'],'en_US')
                self.assertEqual(c.status()['effective_voice'],'zh_CN_male')
                self.assertEqual(c.status()['settings']['favorites'][0]['target'],'XLX002A')
            with application(folder, 0) as (c, url, token):
                self.assertEqual(c.status()['settings']['ui_language'],'en_US')
                self.assertEqual(c.status()['effective_voice'],'zh_CN_male')
                self.assertEqual(json.loads((Path(folder)/'ui-language.json').read_text()),{'ui_language':'en_US'})

    def test_legacy_language_migration_and_station_change(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            web_atomic_json(path/'config.local.json',BASE)
            legacy=WebControl({}, {'en_US':object()},'en_US',path/'web.json','N0CALL',lambda _:None,ui_language='en_US')
            legacy.change_settings({'favorites':[{'target':'REF030C','note':'Example'}]})
            with application(folder,0) as (c,_,__):
                self.assertEqual(c.status()['settings']['ui_language'],'en_US')
                self.assertEqual(c.status()['settings']['favorites'][0]['target'],'REF030C')
                self.assertTrue((path/'ui-language.json').exists())
                c.change_settings({'ui_language':'zh_CN'})
                c.save_configuration(dict(BASE,callsign='N1ABC'))
                self.assertEqual(c.status()['settings']['ui_language'],'zh_CN')
            c=ManagedController(folder)
            try: self.assertEqual(c.status()['settings']['ui_language'],'zh_CN')
            finally: c.close()

    def test_save_failure_never_acknowledged_and_corrupt_file_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'ui-language.json';path.write_text('{bad',encoding='utf-8')
            with application(folder,0) as (c,url,token):
                self.assertEqual(path.read_text(),'{bad')
                self.assertEqual(c.status()['settings']['ui_language'],'zh_CN')
                with patch('d75gateway.ui_preferences.web_atomic_json',side_effect=OSError('read-only')):
                    code,result=request(url,token,'/api/settings',{'ui_language':'en_US'})
                    self.assertEqual(code,200);self.assertFalse(result['saved'])
                    self.assertEqual(result['settings']['ui_language'],'zh_CN')
                    self.assertEqual(c.dashboard_language(),'zh_CN')
                self.assertEqual(path.read_text(),'{bad')
                self.assertTrue(c.change_settings({'ui_language':'en_US'})['saved'])

    def test_language_only_during_transitions(self):
        with tempfile.TemporaryDirectory() as folder:
            c=ManagedController(folder)
            try:
                for phase in ('starting','stopping'):
                    c.phase=phase
                    self.assertTrue(c.change_settings({'ui_language':'en_US'})['saved'])
                    with self.assertRaises(ValueError): c.change_settings({'voice_mode':'off'})
            finally:
                c.phase='stopped';c.close()


class OpaqueTransport(RadioTransport):
    """A non-selectable radio object; only this adapter may poll its socket."""
    def __init__(self):
        self.peers=[];self.events=[]

    def validate(self): self.events.append('validate')

    @contextmanager
    def ownership(self,address):
        self.events.append('lock')
        try: yield
        finally: self.events.append('unlock')

    def check_available(self): self.events.append('check')

    @contextmanager
    def connect(self,address,stopping):
        self.events.append('connect')
        a,b=socket.socketpair();a.settimeout(.5);self.peers.append(b)
        class Stream:
            def recv(self,n): return a.recv(n)
            def sendall(self,data): a.sendall(data)
        stream=Stream();stream.underlying=a
        try: yield stream
        finally:
            a.close();self.events.append('close')

    def readable(self,stream,udp,timeout):
        ready=select.select([stream.underlying]+([udp] if udp is not None else []),[],[],timeout)[0]
        return [stream if x is stream.underlying else x for x in ready]

    def devices(self): return [{'name':'Synthetic radio','address':BASE['address']}]


class TransportTests(unittest.TestCase):
    def test_desktop_contract_retains_timeouts_channel_and_readiness(self):
        from unittest.mock import MagicMock
        sock=MagicMock();sock.__enter__.return_value=sock
        with patch.object(runner.socket,'socket',return_value=sock), patch.object(runner,'wait_readable',return_value=[sock]) as wait:
            t=runner.DesktopRadioTransport()
            # Constants may be unavailable on an offline Python build; supply
            # a synthetic API without requiring the OS Bluetooth stack.
            with patch.object(runner.socket,'AF_BLUETOOTH',31,create=True),patch.object(runner.socket,'BTPROTO_RFCOMM',3,create=True):
                with t.connect(BASE['address'],lambda:False) as stream:
                    self.assertIs(stream,sock);sock.connect.assert_called_once_with((BASE['address'],2))
                    self.assertEqual([x.args[0] for x in sock.settimeout.call_args_list],[10,.5])
                    self.assertEqual(t.readable(stream,None,.02),[sock]);wait.assert_called_once_with([sock],.02)
            sock.__exit__.assert_called_once()

    def test_injected_transport_managed_reconnect_and_cleanup(self):
        transport=OpaqueTransport()
        try:
            # A future Android adapter must not require desktop socket creation,
            # systemctl, the desktop radio lock or selectable radio handles.
            with tempfile.TemporaryDirectory() as folder, \
                 patch.object(runner,'require_rfcomm',side_effect=AssertionError('desktop validate')), \
                 patch.object(runner,'radio_lock',side_effect=AssertionError('desktop lock')), \
                 patch.object(runner,'ensure_stopped',side_effect=AssertionError('systemctl')), \
                 application(folder,0,radio_transport=transport) as (c,url,token):
                self.assertEqual(request(url,token,'/api/devices')[1]['devices'],transport.devices())
                c.change_settings({'ui_language':'en_US'})
                c.save_configuration(dict(BASE,hosts_offline=True,history_enabled=False))
                c.start();wait_for(lambda:c.status()['bluetooth'])
                self.assertFalse(c.status()['tx_allowed'])
                self.assertEqual(c.status()['settings']['ui_language'],'en_US')
                c.change_settings({'ui_language':'zh_CN'})
                transport.peers[0].close()
                wait_for(lambda:len(transport.peers)>=2,seconds=6)
                wait_for(lambda:c.status()['bluetooth'])
                self.assertEqual(c.status()['settings']['ui_language'],'zh_CN')
                c.stop();wait_for(lambda:c.phase=='stopped')
                self.assertEqual(c.status()['settings']['ui_language'],'zh_CN')
                self.assertEqual(transport.events.count('lock'),1)
                self.assertEqual(transport.events.count('unlock'),1)
                self.assertGreaterEqual(transport.events.count('close'),2)
        finally:
            for peer in transport.peers: peer.close()


if __name__=='__main__': unittest.main()
