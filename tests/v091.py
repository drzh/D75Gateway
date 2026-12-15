"""Local decoder deployment and launcher regressions (no RF or real vocoder)."""
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock
import zipfile

from d75gateway import decoder_config
from d75gateway.rx_audio import local_monitor
from d75gateway.launcher.demo_process import DemoProcess, consume_reopen
from d75gateway.launcher.localization import translate
from scripts.setup_rx_decoder import check_arm64, apk_libraries

ROOT = Path(__file__).resolve().parents[1]


class V091Tests(unittest.TestCase):
    def test_decoder_selection_and_environment_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            lib = data/'test.dll'; lib.write_bytes(b'fixture')
            self.assertEqual(decoder_config.selected(data, {}), (None, 'none'))
            decoder_config.save(data, str(lib))
            self.assertEqual(decoder_config.selected(data, {}), (lib.resolve(), 'saved'))
            other = data/'other.dll'
            self.assertEqual(decoder_config.selected(data, {'D75_RX_DECODER':str(other)}), (other, 'environment'))
            with self.assertRaises(ValueError): decoder_config.selected(data, {'D75_RX_DECODER':'relative.dll'})
            decoder_config.clear(data)
            self.assertEqual(decoder_config.selected(data, {}), (None, 'none'))

    def test_malformed_and_load_failure_leave_gateway_alive(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {}, clear=True):
            data = Path(tmp); (data/decoder_config.FILENAME).write_text('{oops')
            log = Mock()
            m = local_monitor(data=data, log=log)
            self.assertFalse(m.status()['available'])
            self.assertTrue(m.status()['decoder_error']); log.assert_called_once(); m.close()
            lib = data/'broken.dll'; lib.write_bytes(b'not a library'); decoder_config.save(data, str(lib))
            m = local_monitor(data=data)
            self.assertFalse(m.status()['available']); self.assertEqual(m.status()['decoder_source'], 'saved'); m.close()

    def test_android_ignores_desktop_selection(self):
        with patch('d75gateway.rx_audio.load_decoder') as load, patch.dict(os.environ, {'D75_RX_DECODER':'bad'}):
            m = local_monitor(bridge=Mock())
            load.assert_called_once_with('libd75rx.so')
            self.assertTrue(m.status()['available']); m.close()

    def test_demo_reopen_and_child_exit(self):
        child = Mock(); child.poll.return_value = None
        with patch('d75gateway.launcher.demo_process.subprocess.Popen', return_value=child) as launch:
            d = DemoProcess()
            try:
                self.assertEqual(d.open('en_US'), 'started')
                marker = d.signal
                self.assertIn('en_US', launch.call_args[0][0]); self.assertEqual(consume_reopen(marker), 'idle')
                self.assertEqual(d.open('en_US'), 'reopened'); self.assertEqual(launch.call_count, 1)
                self.assertEqual(consume_reopen(marker), 'reopen'); self.assertEqual(consume_reopen(marker), 'idle')
                child.poll.return_value = 0
                self.assertEqual(d.open('zh_CN'), 'started'); self.assertEqual(launch.call_count, 2)
                self.assertEqual(consume_reopen(marker), 'exit')
                marker = d.signal
            finally: d.close()
            self.assertEqual(consume_reopen(marker), 'exit')

    def test_language_labels(self):
        self.assertEqual(translate('en_US', 'Demo Mode'), 'Demo Mode')
        self.assertNotEqual(translate('zh_CN', 'Demo Mode'), 'Demo Mode')
        self.assertNotIn('Demo Mode', translate('zh_CN', 'Demo Mode'))

    def test_native_apk_is_explicit(self):
        with tempfile.TemporaryDirectory() as tmp:
            apk = Path(tmp)/'sample.apk'
            with zipfile.ZipFile(apk,'w') as z: z.writestr('lib/arm64-v8a/libpython3.13.so', b'x')
            self.assertEqual(apk_libraries(apk), [])
            with self.assertRaises(ValueError): apk_libraries(apk, local=True)
            with zipfile.ZipFile(apk,'a') as z:
                for name in ('libd75rx.so','libmbe-neo.so'): z.writestr('lib/arm64-v8a/'+name,b'x')
            self.assertEqual(len(apk_libraries(apk, local=True)), 2)
            with self.assertRaises(ValueError): apk_libraries(apk)
            lib = Path(tmp)/'fixture.so'; header=bytearray(64); header[:6]=b'\x7fELF\x02\x01'; struct.pack_into('<HH',header,16,3,183)
            lib.write_bytes(header); check_arm64(lib)
            struct.pack_into('<HH',header,16,3,62); lib.write_bytes(header)
            with self.assertRaises(ValueError): check_arm64(lib)

    @unittest.skipUnless(sys.platform.startswith('linux') and shutil.which('cmake') and shutil.which('c++'), 'CMake/C++ fixture tools unavailable')
    def test_linux_setup_against_installed_fixture(self):
        # Linked mock library, not mbelib-neo or decoded speech. Verify install RPATH and saved path.
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); prefix=root/'prefix'; include=prefix/'include/mbelib-neo'; include.mkdir(parents=True)
            libdir=prefix/'lib'; libdir.mkdir(); cfg=libdir/'cmake/mbe-neo'; cfg.mkdir(parents=True)
            (include/'mbelib.h').write_text('''struct mbe_parms {int n;};
struct mbe_process_result {int n;};
void mbe_initMbeParms(mbe_parms*,mbe_parms*,mbe_parms*);
int mbe_decodeDStarDVData(const unsigned char*,char[4][24]);
int mbe_processAmbe3600x2400Frame(short*,mbe_process_result*,const char[4][24],char*,mbe_parms*,mbe_parms*,mbe_parms*);
''')
            source=root/'mbe.cpp'; source.write_text('''#include <mbelib-neo/mbelib.h>
void mbe_initMbeParms(mbe_parms* a,mbe_parms* b,mbe_parms* c){a->n=b->n=c->n=0;}
int mbe_decodeDStarDVData(const unsigned char*,char[4][24]){return 0;}
int mbe_processAmbe3600x2400Frame(short* out,mbe_process_result*,const char[4][24],char*,mbe_parms*,mbe_parms*,mbe_parms*){for(int i=0;i<160;++i)out[i]=1234;return 0;}
''')
            subprocess.run(['c++','-shared','-fPIC','-I'+str(prefix/'include'),str(source),'-Wl,-soname,libmbe-neo.so','-o',str(libdir/'libmbe-neo.so')],check=True)
            (cfg/'mbe-neo-config.cmake').write_text('''add_library(mbe_neo::mbe_shared SHARED IMPORTED)
set_target_properties(mbe_neo::mbe_shared PROPERTIES IMPORTED_LOCATION "{}/lib/libmbe-neo.so" INTERFACE_INCLUDE_DIRECTORIES "{}/include")
'''.format(prefix,prefix))
            (cfg/'mbe-neo-config-version.cmake').write_text('set(PACKAGE_VERSION "2.2.0")\nset(PACKAGE_VERSION_EXACT TRUE)\nset(PACKAGE_VERSION_COMPATIBLE TRUE)\n')
            env=os.environ.copy(); env.pop('D75_RX_DECODER',None); env.pop('LD_LIBRARY_PATH',None)
            data=root/'data'
            subprocess.run([sys.executable,'-m','scripts.setup_rx_decoder','--approve-local','--target','linux','--mbelib-prefix',str(prefix),'--data-dir',str(data)],cwd=str(ROOT),env=env,check=True,timeout=120,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            path, source=decoder_config.selected(data,{})
            self.assertEqual(source,'saved'); self.assertTrue(path.is_file())
            shutil.rmtree(prefix)
            result=subprocess.check_output([sys.executable,'-m','scripts.check_rx_decoder',str(path)],cwd=str(ROOT),env=env,encoding='utf-8')
            self.assertIn('1234',result)


if __name__ == '__main__':
    unittest.main()
