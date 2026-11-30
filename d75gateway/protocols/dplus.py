"""DPlus UDP handshake, keepalive and DSVT packet codecs."""

import re
import socket

from d75gateway.mmdvm import NULL_SLOW, SILENCE, SYNC, crc16


CONNECT = bytes.fromhex('05 00 18 00 01')


DISCONNECT = bytes.fromhex('05 00 18 00 00')


POLL = bytes.fromhex('03 60 00')


AUTH_PREFIX = bytes.fromhex('1c c0 04 00')


RESULT_PREFIX = bytes.fromhex('08 c0 04 00')


END_PATTERN = bytes.fromhex('55 55 55 55 c8 7a')


def reflector_field(target):
    if not re.fullmatch(r'(REF|XRF|DCS|XLX)[0-9]{3}[A-Z]', target):
        raise ValueError('Invalid reflector (example: REF030C)')
    return (target[:6] + ' ' + target[6]).encode('ascii')


def login_packet(callsign):
    return AUTH_PREFIX + callsign.encode('ascii').ljust(16, b'\x00') + b'DV019999'


def dv_prefix(length, kind, stream, sequence):
    if not 0 < stream < 65536:
        raise ValueError('Bad stream ID')
    return (bytes((length, 0x80)) + b'DSVT' + bytes((kind, 0, 0, 0, 0x20, 0, 2, 1))
            + stream.to_bytes(2, 'little') + bytes((sequence,)))


def tx_header(radio, target, callsign, module, stream):
    if len(radio) != 44 or radio[:3] != b'\xe0\x2c\x10' or crc16(radio[3:-2]) != radio[-2:]:
        raise ValueError('Invalid radio header')
    if radio[22:30] != b'CQCQCQ  ' or radio[30:38].strip() != callsign.encode('ascii'):
        raise ValueError('Only CQ with configured MYCALL is forwarded')
    rpt1 = (callsign.ljust(7) + module).encode('ascii')
    # ircDDBGateway outgoing DPlus routing: RPT1 local, RPT2 destination.
    body = b'\0'*3 + reflector_field(target) + rpt1 + radio[22:42]
    return dv_prefix(58, 0x10, stream, 0x80) + body + crc16(body)


def tx_voice(stream, seq, payload):
    if len(payload) != 12 or not 0 <= seq <= 20:
        raise ValueError('Bad voice payload/sequence')
    # Suppress radio-originated slow data in this initial network release.
    # In particular, do not inadvertently send GPS/location or stale routing.
    slow = SYNC if seq == 0 else NULL_SLOW
    return dv_prefix(29, 0x20, stream, seq) + payload[:9] + slow


def tx_end(stream, seq):
    return dv_prefix(32, 0x20, stream, seq | 0x40) + SILENCE + END_PATTERN


def decode_dv(data):
    if len(data) not in (58, 29, 32) or data[:6] != bytes((len(data), 0x80)) + b'DSVT':
        return None
    stream = int.from_bytes(data[14:16], 'little')
    if not stream:
        return None
    if len(data) == 58 and data[6] == 0x10 and data[16] == 0x80:
        # Some DPlus peers omit/break header CRC; validate ASCII and recompute
        # for the radio. Reject unknown routing later in the RX handler.
        body = data[17:56]
        if not all(32 <= b <= 126 for b in body[3:]):
            return None
        return ('header', stream, body)
    if data[6] != 0x20 or (data[16] & 0x3f) > 20:
        return None
    if len(data) == 32 or data[16] & 0x40:
        return ('end', stream, data[16] & 0x3f)
    if len(data) == 29:
        return ('voice', stream, (data[16] & 0x3f, data[17:29]))
    return None


class DPlusLink:
    """One connected UDP socket, no fixed local port or inbound listener."""
    def __init__(self, hosts, callsign, log, on_state, on_dv, port=20001):
        self.hosts, self.callsign, self.log = hosts, callsign, log
        self.on_state, self.on_dv, self.port = on_state, on_dv, port
        self.sock, self.target = None, None
        self.state = 'idle'
        self.last_rx = self.next_send = self.deadline = 0.0
        self.retry_at, self.backoff = 0.0, 2.0

    @property
    def linked(self):
        return self.state in ('rw', 'ro')

    def _state(self, state, now):
        self.state = state
        self.on_state(state, self.target, now)

    def close(self, notify=True):
        if self.sock is not None:
            if notify:
                try:
                    self.sock.send(DISCONNECT)
                    self.sock.send(DISCONNECT)
                except OSError:
                    pass
            self.sock.close()
            self.sock = None
        self.state = 'idle'

    def unlink(self, now):
        self.close()
        self.target = None
        self.backoff = 2.0
        self._state('idle', now)

    def request(self, target, now):
        reflector_field(target)
        if target[:6] not in self.hosts:
            self.log('REF host not found: ' + target[:6])
            return False
        self.close()
        self.target = target
        self.backoff = 2.0
        self.retry_at = now
        self._state('waiting', now)
        return True

    def fail(self, reason, now, retry=True):
        self.log('DPlus: ' + reason)
        self.close()
        if retry and self.target:
            self.retry_at = now + self.backoff
            self.backoff = min(self.backoff * 2, 60.0)
            self._state('waiting', now)
            self.log('DPlus retry in {:.0f}s'.format(self.retry_at - now))
        else:
            self._state('refused', now)

    def send(self, data, now):
        if self.sock is None:
            return False
        try:
            self.sock.send(data)
            return True
        except OSError as exc:
            self.fail('UDP send: {}'.format(exc), now)
            return False

    def tick(self, now, allow_connect=True):
        if self.state == 'waiting' and now >= self.retry_at and allow_connect:
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                self.sock = sock
                sock.setblocking(False)
                sock.connect((self.hosts[self.target[:6]], self.port))
                self.log('DPlus connecting {} via {}:{}'.format(self.target, *sock.getpeername()))
                self._state('challenge', now)
                self.deadline = now + 8.0
                self.next_send = now + 1.0
                self.send(CONNECT, now)
            except OSError as exc:
                self.fail('connect: {}'.format(exc), now)
        elif self.state in ('challenge', 'auth'):
            if now >= self.deadline:
                self.fail('handshake timeout', now)
            elif now >= self.next_send:
                self.next_send = now + 1.0
                self.send(CONNECT if self.state == 'challenge' else login_packet(self.callsign), now)
        elif self.linked:
            if now - self.last_rx > 30.0:
                self.fail('keepalive timeout', now)
            elif now >= self.next_send:
                self.next_send = now + 1.0
                self.send(POLL, now)

    def receive(self, now):
        # Bound per-loop work to prevent UDP backlog from starving audio.
        for _ in range(32):
            if self.sock is None:
                return
            try:
                data = self.sock.recv(2048)
            except BlockingIOError:
                return
            except OSError as exc:
                self.fail('UDP recv: {}'.format(exc), now)
                return
            self.handle(data, now)

    def handle(self, data, now):
        if data == CONNECT and self.state in ('challenge', 'auth'):
            self._state('auth', now)
            self.next_send = now + 1.0
            self.send(login_packet(self.callsign), now)
        elif len(data) == 8 and data[:4] == RESULT_PREFIX and self.state == 'auth':
            status = data[4:]
            if status in (b'OKRW', b'OKRO'):
                self.last_rx, self.next_send, self.backoff = now, now, 2.0
                self._state('rw' if status == b'OKRW' else 'ro', now)
                self.log('DPlus authenticated {} ({})'.format(self.target, status.decode()))
            else:
                self.fail('login refused: {!r}'.format(status), now, retry=False)
        elif self.linked:
            if data == POLL:
                self.last_rx = now
            elif data == DISCONNECT:
                self.fail('server disconnected', now)
            else:
                decoded = decode_dv(data)
                if decoded:
                    self.last_rx = now
                    self.on_dv(decoded, now)
