"""Android preview transport; no Java imports in the shared package.

The native bridge owns the RFCOMM socket and its blocking reader/writer.
Base64 is only an in-process byte conversion, never a network protocol.
"""
import base64
from contextlib import contextmanager
import json
import select
import threading
import time

from d75gateway.radio_transport import RadioTransport
from d75gateway.platform_io import monotonic


def native_call(method, *args):
    try:
        return method(*args)
    except Exception as exc:
        raise OSError('Android Bluetooth operation failed: {}'.format(str(exc)[:180])) from exc


class AndroidStream:
    def __init__(self, connection):
        self.connection = connection
        self.pending = b''

    def ready(self):
        return bool(self.pending) or bool(native_call(self.connection.hasData))

    def recv(self, size):
        if size <= 0:
            return b''
        if self.pending:
            raw, self.pending = self.pending[:size], self.pending[size:]
            return raw
        encoded = native_call(self.connection.readChunk)
        if not encoded:
            return b''  # EOF; readable() checks first and there is only one reader.
        try:
            raw = base64.b64decode(str(encoded), validate=True)
        except ValueError as exc:
            raise OSError('Invalid native radio buffer') from exc
        if len(raw) > 4096:
            raise OSError('Oversize native radio buffer')
        self.pending = raw[size:]
        return raw[:size]

    def sendall(self, data):
        native_call(self.connection.writeChunk, base64.b64encode(data).decode('ascii'))


class AndroidRadioTransport(RadioTransport):
    def __init__(self, bridge):
        self.bridge = bridge
        self.lock = threading.Lock()

    def validate(self):
        if not native_call(self.bridge.isReady):
            raise OSError('Enable Bluetooth and grant Nearby devices permission')

    @contextmanager
    def ownership(self, address):
        if not self.lock.acquire(False):
            raise RuntimeError('Android radio is already in use')
        try:
            yield
        finally:
            self.lock.release()

    def check_available(self):
        if native_call(self.bridge.isStopping):
            raise OSError('Android preview stopping')
        # Bluetooth-off is recoverable in connect(), not a fatal preflight.

    @contextmanager
    def connect(self, address, stopping):
        self.validate()
        connection = native_call(self.bridge.open, address)
        try:
            deadline = monotonic() + 10
            while True:
                if stopping() or native_call(self.bridge.isStopping):
                    raise OSError('Bluetooth connection cancelled')
                state = int(native_call(connection.connectState))
                if state == 1:
                    break
                if state < 0:
                    raise OSError('SPP connection failed: ' + str(native_call(connection.failure))[:180])
                if monotonic() >= deadline:
                    raise OSError('SPP connection timed out')
                time.sleep(.01)
            yield AndroidStream(connection)
        finally:
            native_call(connection.close)

    def readable(self, stream, udp, timeout):
        deadline = monotonic() + max(0, timeout)
        while True:
            ready = [stream] if stream.ready() else []
            if udp is not None and select.select([udp], [], [], 0)[0]:
                ready.append(udp)
            remaining = deadline - monotonic()
            if ready or remaining <= 0:
                return ready
            time.sleep(min(.002, remaining))

    def devices(self):
        try:
            result = json.loads(str(native_call(self.bridge.devicesJson)))
            return [dict(name=str(x['name'])[:128], address=str(x['address'])) for x in result][:100]
        except (TypeError, ValueError, KeyError) as exc:
            raise OSError('Invalid paired device list') from exc
