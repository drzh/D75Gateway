"""Deployment assets and legacy service safety tests; no live services."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from d75gateway.hosts import load_multi_hosts
from d75gateway.resource_setup import import_resources, check_resources, DEFAULT_DATA_DIR
from d75gateway.runner import ensure_stopped
from d75gateway.platform_io import IS_WINDOWS
from tests.run_offline import write_synthetic_bank


class ResourcesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / 'source'
        self.source.mkdir()
        self.dest = self.root / 'private'
        for name, text in {'DPlus_Hosts.txt': 'REF030 ref.example\n',
                           'DExtra_Hosts.txt': 'XRF757 xrf.example\n',
                           'DCS_Hosts.txt': 'DCS002 dcs.example\nXLX002 custom.example\n'}.items():
            (self.source / name).write_text(text)
        for lang in ('en_US', 'en_GB'):
            write_synthetic_bank(self.source, lang, 1)

    def do_import(self):
        with redirect_stdout(io.StringIO()):
            return import_resources(self.dest, [self.source], [self.source])

    def test_import_independent_copy_and_custom_xlx(self):
        counts = self.do_import()
        self.assertEqual(counts['hosts/dcs.txt'], 2)
        self.assertEqual(len(counts), 5)
        self.assertEqual(load_multi_hosts(self.dest / 'hosts')['XLX002'], ('dcs','custom.example',30051))
        (self.source / 'DCS_Hosts.txt').unlink()
        (self.source / 'en_US.ambe').unlink()
        self.assertEqual(check_resources(self.dest), counts)
        self.assertEqual(self.do_import(), counts)

    def test_existing_custom_data_preserved(self):
        self.do_import()
        dest = self.dest / 'hosts/dcs.txt'
        dest.write_text('XLX002 override.example\n')
        self.do_import()
        self.assertEqual(dest.read_text(), 'XLX002 override.example\n')

    def test_missing_input_fails_before_copy(self):
        (self.source / 'DCS_Hosts.txt').unlink()
        with self.assertRaises(FileNotFoundError):
            self.do_import()
        self.assertFalse(self.dest.exists())

    def test_invalid_audio_fails_before_copy(self):
        (self.source / 'en_US.ambe').write_bytes(b'garbage')
        with self.assertRaises(ValueError):
            self.do_import()
        self.assertFalse(self.dest.exists())

    def test_incomplete_existing_pair_is_not_overwritten(self):
        audio = self.dest / 'audio'
        audio.mkdir(parents=True)
        (audio / 'en_US.ambe').write_bytes(b'partial')
        with self.assertRaises(ValueError):
            self.do_import()
        self.assertEqual((audio / 'en_US.ambe').read_bytes(), b'partial')

    def test_optional_chinese_bank(self):
        write_synthetic_bank(self.source, 'zh_CN_female', 3)
        with redirect_stdout(io.StringIO()):
            counts = import_resources(self.dest, [self.source], [self.source], [self.source])
        self.assertIn('audio/zh_CN_female', counts)

    def test_cli_resolves_packaged_paths(self):
        self.do_import()
        from d75gateway import cli
        argv = ['d75gateway','--callsign','N0CALL','--address','00:11:22:33:44:55','--network','--run','--data-dir',str(self.dest)]
        with patch.object(sys,'argv',argv), patch.object(cli,'run_ref') as run:
            cli.main()
        args, bank = run.call_args[0]
        self.assertEqual(args.hosts_dir, str(self.dest / 'hosts'))
        self.assertEqual(args.audio_dir, str(self.dest / 'audio'))
        self.assertEqual(args.voice_dir, args.audio_dir)
        self.assertGreater(bank.count, 0)
        with patch.object(sys,'argv',argv+['--hosts-dir','explicit']), patch.object(cli,'run_ref') as run:
            cli.main()
        self.assertEqual(run.call_args[0][0].hosts_dir,'explicit')
        self.assertEqual(DEFAULT_DATA_DIR.name, 'D75Gateway' if IS_WINDOWS else 'resources')

    def test_old_service_absent_or_inactive(self):
        for code, load in [(0,'loaded'),(0,'masked'),(0,'not-found'),(1,'not-found'),(4,'not-found')]:
            with patch('d75gateway.runner.IS_WINDOWS', False), patch('d75gateway.runner.subprocess.run', return_value=subprocess.CompletedProcess([],code,'LoadState={}\nActiveState=inactive\n'.format(load),'')):
                ensure_stopped()

    def test_old_service_active_or_uncertain_rejected(self):
        for code, out in [(0,'LoadState=loaded\nActiveState=active\n'),(0,'LoadState=loaded\nActiveState=activating\n'),(0,'LoadState=not-found\nActiveState=active\n'),(1,''),(1,'LoadState=loaded\nActiveState=inactive\n')]:
            with patch('d75gateway.runner.IS_WINDOWS', False), patch('d75gateway.runner.subprocess.run', return_value=subprocess.CompletedProcess([],code,out,'')):
                with self.assertRaises(RuntimeError):
                    ensure_stopped()


if __name__ == '__main__':
    unittest.main()
