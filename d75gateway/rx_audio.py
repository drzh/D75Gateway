"""Receive-only monitor. The radio thread never decodes or waits for audio."""
import base64
from collections import deque
import ctypes
import math
from pathlib import Path
import os
import struct
import threading
import time


class TestTone:
    """Offline demo only. One 20 ms cycle block, explicitly labelled in UI."""
    def decode(self, data):
        return struct.pack('<160h', *(int(2500*math.sin(i*math.pi/8)) for i in range(160)))


class Decoder:
    def __init__(self, lib):
        self.lib = lib
        lib.d75_reset()

    def decode(self, data):
        if len(data) != 9:
            raise ValueError('Expected nine AMBE bytes')
        out = ctypes.create_string_buffer(320)
        if self.lib.d75_decode(data, out) != 0:
            raise ValueError('Decoder failed')
        return out.raw


def load_decoder(path):
    """Bind the documented ABI; only load a user-approved local library."""
    # Use only the approved library directory for adjacent Windows dependencies.
    if os.name == "nt" and os.path.isabs(str(path)) and hasattr(os, "add_dll_directory"):
        with os.add_dll_directory(str(Path(path).parent)):
            lib = ctypes.CDLL(str(path))
    else:
        lib = ctypes.CDLL(str(path))
    lib.d75_reset.argtypes = []
    lib.d75_reset.restype = None
    lib.d75_decode.argtypes = [ctypes.c_char_p, ctypes.c_void_p]
    lib.d75_decode.restype = ctypes.c_int
    return lib


def local_monitor(bridge=None, data=None, log=None):
    from d75gateway.decoder_config import selected
    factory, error, source = None, '', 'android' if bridge is not None else 'none'
    try:
        path = 'libd75rx.so' if bridge is not None else None
        if bridge is None:
            path, source = selected(data)
        if path is None:
            error = 'No approved local decoder selected'
        else:
            lib = load_decoder(path)
            factory = lambda: Decoder(lib)
    except (AttributeError, OSError, ValueError) as exc:
        error = '{}: {}'.format(type(exc).__name__, exc)[:500]
    if error and log:
        log('RX monitor unavailable: %s' % error)
    return Monitor(factory, bridge, error, source)


class Monitor:
    def __init__(self, factory=None, bridge=None, error="", source="none"):
        self.factory, self.bridge = factory, bridge
        self.decoder_error, self.decoder_source = error, source
        self.enabled = self.closed = self.failed = False
        self.volume, self.dropped, self.generation = 65, 0, 0
        self.input, self.output = deque(maxlen=10), deque(maxlen=10)
        self.lock = threading.Lock()
        self.worker = None
        self.lease = 0

    def status(self):
        return dict(available=bool(self.factory) and not self.closed, enabled=self.enabled,
                    native=self.bridge is not None, volume=self.volume, dropped=self.dropped,
                    generation=self.generation, failed=self.failed, tone=self.factory is TestTone,
                    decoder_error=self.decoder_error, decoder_source=self.decoder_source)

    def configure(self, data):
        if (not isinstance(data, dict) or not data or set(data)-{'volume', 'enabled'}
                or type(data.get('enabled', False)) is not bool
                or type(data.get('volume', 0)) is not int or not 0 <= data.get('volume', 0) <= 100):
            raise ValueError('Invalid audio settings')
        with self.lock:
            if self.closed or (data.get('enabled') and not self.factory):
                raise ValueError('Decoder unavailable')
            self.volume = data.get('volume', self.volume)
            if 'enabled' in data:
                self.enabled = False
                self.flush()
                self.failed = False
                if self.factory:
                    self.decoder_error = ""
                if data['enabled']:
                    self.lease = time.monotonic()+4
                    self.enabled = True
                    if self.worker is None:
                        self.worker = threading.Thread(target=self.run, daemon=True, name='rx-monitor')
                        self.worker.start()
            return self.status()

    def offer(self, data):
        if self.enabled and len(data) == 9:
            if len(self.input) == self.input.maxlen:
                self.dropped += 1
            self.input.append((self.generation, data))

    def flush(self):
        self.generation += 1
        self.input.clear()
        self.output.clear()

    def read(self):
        self.lease = time.monotonic()+4
        generation = self.generation
        chunks = []
        for _ in range(10):
            try:
                tag, chunk = self.output.popleft()
            except IndexError:
                break
            if tag == generation:
                chunks.append(chunk)
        result = self.status()
        result['pcm'] = base64.b64encode(b''.join(chunks)).decode() if (
            self.enabled and generation == result['generation']) else ''
        return result

    def run(self):
        current, decoder = -1, None
        while not self.closed:
            try:
                if current != self.generation:
                    current, decoder = self.generation, None
                    if self.bridge:
                        self.bridge.flushAudio()
                if self.enabled and not self.bridge and time.monotonic() > self.lease:
                    self.enabled = False
                    self.flush()
                try:
                    tag, data = self.input.popleft()
                except IndexError:
                    time.sleep(.005 if self.enabled else .05)
                    continue
                if tag != current or not self.enabled:
                    continue
                if decoder is None:
                    decoder = self.factory()
                pcm = decoder.decode(data)
                if len(pcm) != 320:
                    raise ValueError('Invalid decoder frame')
                if tag != self.generation or not self.enabled:
                    continue
                if self.bridge:
                    self.bridge.playAudio(base64.b64encode(pcm).decode(), self.volume)
                else:
                    if len(self.output) == self.output.maxlen:
                        self.dropped += 1
                    self.output.append((tag, pcm))
            except Exception as exc:
                self.decoder_error = "{}: {}".format(type(exc).__name__, exc)[:500]
                self.enabled, self.failed = False, True
                self.flush()
                current = self.generation
                time.sleep(.05)
        if self.bridge:
            self.bridge.flushAudio()

    def close(self):
        with self.lock:
            self.enabled, self.closed = False, True
            self.flush()
        if self.worker:
            self.worker.join(timeout=.5)
