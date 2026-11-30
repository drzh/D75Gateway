"""Synthetic voice tests: no actual codec, TTS or physical Bluetooth."""
import socket
import threading
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import unittest
from d75gateway.mmdvm import EOT, SILENCE, frame, validate
from d75gateway.voice_preview import packets_from_raw, play_stream
from d75gateway.voice_builder import generate, SAMPLE_TEXT


class PreviewTests(unittest.TestCase):
    def test_sample_generation_and_resume(self):
        args=SimpleNamespace(tts='fake-tts',ffmpeg='fake-ffmpeg',encoder='fake-enc',voice='test',rate='-5%',no_trim=True)
        calls=[]
        def fake_run(argv):
            calls.append(argv[0])
            if argv[0]=='fake-tts': Path(argv[-1]).write_bytes(b'test')
            elif argv[0]=='fake-ffmpeg': Path(argv[-1]).write_bytes(b'\0'*321*2)
            else:
                self.assertEqual(argv[1],'--dstar')
                self.assertEqual(Path(argv[2]).stat().st_size%320,0)
                Path(argv[3]).write_bytes(SILENCE*(Path(argv[2]).stat().st_size//320))
        with tempfile.TemporaryDirectory() as d, patch('d75gateway.voice_builder.shutil.which',return_value='/fake'), patch('d75gateway.voice_builder.run',side_effect=fake_run):
            work=Path(d)
            generate(args,work,{'preview':SAMPLE_TEXT})
            self.assertEqual(calls,['fake-tts','fake-ffmpeg','fake-enc'])
            self.assertEqual((work/'preview.dstar').read_bytes(),SILENCE*3)
            generate(args,work,{'preview':SAMPLE_TEXT})
            self.assertEqual(len(calls),3)
            with self.assertRaises(ValueError): generate(args,work,{'preview':'different'})

    def test_bad_encoder_duration(self):
        args=SimpleNamespace(tts='fake-tts',ffmpeg='fake-ffmpeg',encoder='fake-enc',voice='test',rate='-5%',no_trim=True)
        def fake_run(argv):
            Path(argv[-1]).write_bytes(b'\0'*3200 if argv[0]=='fake-ffmpeg' else SILENCE)
        with tempfile.TemporaryDirectory() as d, patch('d75gateway.voice_builder.shutil.which',return_value='/fake'), patch('d75gateway.voice_builder.run',side_effect=fake_run):
            with self.assertRaisesRegex(ValueError,'frame count mismatch'): generate(args,Path(d),{'preview':SAMPLE_TEXT})
            self.assertFalse((Path(d)/'preview.dstar').exists())

    def test_layout(self):
        raw = bytes(range(18))
        p = packets_from_raw(raw,'N0CALL')
        validate(p)
        self.assertEqual(len(p),84)
        self.assertEqual(p[41][3:12],raw[:9])
        self.assertEqual(p[42][3:12],raw[9:])
        for bad in (b'',b'a',b'\0'*4509):
            with self.assertRaises(ValueError): packets_from_raw(bad,'N0CALL')

    def test_stream(self):
        p = packets_from_raw(SILENCE,'N0CALL')
        a,b = socket.socketpair()
        with a,b:
            play_stream(a,p,settle=0)
            a.shutdown(socket.SHUT_WR)
            data = bytearray()
            while True:
                c = b.recv(4096)
                if not c: break
                data.extend(c)
            self.assertEqual(bytes(data),b''.join(p))

    def test_busy_and_nak(self):
        p = packets_from_raw(SILENCE,'N0CALL')
        for packet in (p[0],frame(0x7f,b'\x11\x01')):
            a,b = socket.socketpair()
            with a,b:
                b.sendall(packet)
                with self.assertRaises(RuntimeError): play_stream(a,p,settle=.05)
                b.setblocking(False)
                with self.assertRaises(BlockingIOError): b.recv(4096)

    def test_interrupt_after_header(self):
        p = packets_from_raw(SILENCE,'N0CALL')
        a,b=socket.socketpair()
        got=[]
        def radio():
            buf=bytearray()
            while len(buf)<len(p[0]): buf.extend(b.recv(4096))
            got.append(bytes(buf))
            b.sendall(p[0])
            got.append(b.recv(4096))
        with a,b:
            b.settimeout(2)
            t=threading.Thread(target=radio);t.start()
            with self.assertRaises(RuntimeError): play_stream(a,p,settle=0)
            t.join(2)
            self.assertEqual(got,[p[0],EOT])

if __name__=='__main__': unittest.main()
