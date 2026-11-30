"""Cross-platform regression for the native Windows compatibility layer."""
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from d75gateway import platform_io
from d75gateway.audio import web_banks
from d75gateway.mmdvm import EOT, SYNC, SILENCE, frame, make_header
from d75gateway.sessions.local import Session
from d75gateway.sessions.reflector import RefSession
from d75gateway.web.control import WebControl, web_atomic_json
from d75gateway.windows_app import create_token, gateway_args, load_config, prompt_config, validate_config


class WindowsNativeTests(unittest.TestCase):
    def test_windows_readiness_never_mixes_providers(self):
        # Exercise the Windows code path using ordinary sockets on any OS.
        a,b = socket.socketpair()
        c,d = socket.socketpair()
        real_select = platform_io.select.select
        def same_provider_only(reads, writes, errors, timeout):
            self.assertEqual(len(reads), 1)
            return real_select(reads, writes, errors, timeout)
        try:
            with patch.object(platform_io, 'IS_WINDOWS', True), patch.object(platform_io.select, 'select', same_provider_only):
                self.assertEqual(platform_io.wait_readable([a,c], 0.005), [])
                d.sendall(b'x')
                self.assertEqual(platform_io.wait_readable([a,c], 0.1), [c])
                b.sendall(b'y')
                self.assertEqual(platform_io.wait_readable([a,c], 0.1), [a,c])
        finally:
            for item in (a,b,c,d): item.close()

    def test_radio_lock_released_and_exclusive(self):
        addr = '00:00:00:00:00:01'
        with platform_io.radio_lock(addr):
            with self.assertRaises(RuntimeError):
                with platform_io.radio_lock(addr):
                    self.fail('duplicate lock granted')
        with platform_io.radio_lock(addr):
            pass

    def test_no_voice_local_echo_and_status(self):
        log, sent = [], []
        s = Session(None, 'N0CALL', sent.append, log.append, False, True, 'C', 30)
        s.start(0)
        s.say('notlinked', None, 0)
        self.assertIsNone(s.queued)
        speech = [frame(0x11, SILENCE+SYNC)]
        s.handle_command('       E', speech, 0)
        self.assertEqual(s.queued[0], [make_header('N0CALL'), speech[0], EOT])
        s.say('notlinked', None, 0.1)
        self.assertEqual(s.queued[0][1], speech[0])

    def test_no_voice_network_status_does_not_delete_echo(self):
        s = RefSession(None, 'N0CALL', lambda x: None, lambda x: None, {})
        s.say('notlinked', None, 0)
        self.assertIsNone(s.status_frames)
        self.assertIsNone(s.queued)
        s.handle_command('       E', [frame(0x11, SILENCE+SYNC)], 1)
        pending = s.queued
        s.say('notlinked', None, 2)
        s.invalidate_status()
        self.assertIs(s.queued, pending)

    def test_no_voice_dashboard_reports_truthful_availability(self):
        with tempfile.TemporaryDirectory() as folder:
            banks = web_banks(folder, None, None, 'en_US', lambda x: None)
            self.assertEqual(banks, {})
            control = WebControl({}, banks, 'en_US', None, 'N0CALL', lambda x: None)
            self.assertEqual(control.voice(), (None, None, 'off'))
            self.assertEqual(control.status()['available_voices'], [])
            self.assertIsNone(control.status()['effective_voice'])
            with self.assertRaisesRegex(ValueError, 'No voice bank'):
                control.enqueue(dict(action='preview', voice_language='en_US', voice_mode='full'))

    def test_config_roundtrip_and_safe_default(self):
        values = iter(('n0call', '00-00-00-00-00-01', 'xlx002a', ''))
        cfg = prompt_config(input_fn=lambda _: next(values))
        self.assertFalse(cfg['enable_tx'])
        self.assertEqual(cfg['address'], '00:00:00:00:00:01')
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder); config=root/'config.local.json'; token=root/'web.token'
            self.assertIsNone(load_config(config))
            web_atomic_json(config, cfg)
            self.assertEqual(load_config(config), cfg)
            first=create_token(token); self.assertEqual(create_token(token), first)
            args=gateway_args(root,cfg)
            self.assertNotIn('--enable-tx', args)
            self.assertIn('--allow-no-audio', args)
            self.assertIn('127.0.0.1', args)
            self.assertIn('XLX002A', args)
            self.assertIn('--enable-tx', gateway_args(root,dict(cfg,enable_tx=True)))
            config.write_text('{invalid', encoding='utf-8')
            with self.assertRaises(ValueError): load_config(config)

    def test_config_validation(self):
        base=dict(callsign='N0CALL', address='00:00:00:00:00:01', reflector='', enable_tx=False)
        for invalid in (dict(address='not-mac'), dict(callsign='BAD CALL'), dict(reflector='XLX999'), dict(enable_tx='true')):
            with self.assertRaises(ValueError): validate_config(dict(base, **invalid))

    def test_windows_does_not_invoke_systemctl(self):
        from d75gateway import runner
        with patch.object(runner,'IS_WINDOWS',True), patch.object(runner.subprocess,'run') as run:
            runner.ensure_stopped()
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
