"""Release-readiness checks without a radio, native UI, signing key or SDK."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from d75gateway import __version__
from d75gateway.demo import main
from d75gateway.launcher import windowed_entry
from scripts.verify_android import validate

ROOT = Path(__file__).resolve().parents[1]


class ReleaseTests(unittest.TestCase):
    def test_cli_version_and_demo_check(self):
        self.assertEqual(subprocess.check_output([sys.executable, '-m', 'd75gateway', '--version'], cwd=str(ROOT), encoding='utf-8').strip(), __version__)
        result = subprocess.check_output([sys.executable, '-m', 'd75gateway', '--demo', '--demo-check'], cwd=str(ROOT), encoding='utf-8', timeout=20)
        self.assertIn('PASS: packaged Demo HTTP', result)

    def test_gui_entry_demo_dispatch(self):
        argv = ['D75Gateway.exe', '--demo', '--port', '0', '--demo-profile', 'qso']
        with patch.object(sys, 'argv', argv), patch('d75gateway.demo.main', return_value=0) as run:
            self.assertEqual(windowed_entry.main(), 0)
            run.assert_called_once_with(argv[1:], window=True)

    def test_gui_entry_demo_http(self):
        with patch.object(sys, 'argv', ['D75Gateway.exe', '--demo', '--demo-check']):
            self.assertEqual(windowed_entry.main(), 0)

    def test_invalid_demo_port(self):
        with self.assertRaises(SystemExit) as err:
            main(['--demo', '--port', '-1'])
        self.assertEqual(err.exception.code, 2)

    def test_apk_certificate_pin_and_debug_mode(self):
        cert = 'a'*64
        signers = 'Signer #1 certificate SHA-256 digest: '+cert+'\n'
        manifest = "package: name='org.d75gateway.preview' versionCode='900' versionName='0.9.0' platformBuildVersionName='15'\n"
        self.assertEqual(validate(signers, manifest, 'signed', ':'.join(['AA']*32)), cert)
        self.assertEqual(validate(signers, manifest+'application-debuggable\n', 'preview'), cert)
        for args in [(signers, manifest, 'signed', 'b'*64),
                     (signers, manifest+'application-debuggable\n', 'signed', ''),
                     (signers, manifest, 'preview', ''),
                     (signers, manifest.replace('900', '899'), 'signed', ''),
                     (signers+signers.replace('#1','#2'), manifest, 'signed', ''),
                     (signers, manifest+'application-debuggable\n', 'preview', cert)]:
            with self.assertRaises(ValueError):
                validate(*args)

    @unittest.skipUnless(os.name == 'posix' and shutil.which('c++'), 'C++ fixture compiler unavailable')
    def test_decoder_adapter_abi_fixture(self):
        # This fixture models the published 2.2 API signatures, NOT a vocoder.
        from scripts.check_rx_decoder import check
        from d75gateway.rx_audio import Decoder, load_decoder
        import struct
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            header = root/'mbelib-neo/mbelib.h'
            header.parent.mkdir()
            header.write_text('''struct mbe_parms {int n;};
struct mbe_process_result {int n;};
inline void mbe_initMbeParms(mbe_parms* a,mbe_parms* b,mbe_parms* c){a->n=b->n=c->n=0;}
inline int mbe_decodeDStarDVData(const unsigned char* b,char m[4][24]){m[0][0]=b[0]==255;return m[0][0]?-1:0;}
inline int mbe_processAmbe3600x2400Frame(short* out,mbe_process_result*,const char m[4][24],char*,mbe_parms* a,mbe_parms*,mbe_parms*){for(int i=0;i<160;++i)out[i]=-1234+a->n;++a->n;return 2;}
''')
            lib = root/'fixture.so'
            subprocess.run(['c++','-std=c++17','-shared','-fPIC','-I'+str(root),str(ROOT/'scripts/d75rx.cpp'),'-o',str(lib)], check=True, timeout=20)
            bank = root/'bank.ambe'; bank.write_bytes(b'AMBE'+b'\x00'*18)
            self.assertEqual(check(lib, bank)['peak'], 1234)
            decoder = Decoder(load_decoder(lib))
            self.assertEqual(struct.unpack('<160h', decoder.decode(b'\0'*9))[0], -1234)
            self.assertEqual(struct.unpack('<160h', decoder.decode(b'\0'*9))[0], -1233)
            with self.assertRaises(ValueError): decoder.decode(b'\xff'*9)
            with self.assertRaises(ValueError): decoder.decode(b'\0'*8)
