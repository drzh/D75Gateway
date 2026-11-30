"""Multi-protocol reflector link with a single selected UDP transport."""

import socket

from d75gateway.mmdvm import crc16
from d75gateway.protocols.dplus import CONNECT, DPlusLink, decode_dv
from d75gateway.protocols.legacy import dcs_packet, dextra_packet, legacy_connect, legacy_disconnect, legacy_poll, module_field, wire_target


class MultiLink(DPlusLink):
    """One selected transport and socket at a time. Never interlinks as a reflector."""
    def __init__(self, entries, callsign, log, on_state, on_dv, local_module='C'):
        super().__init__(entries, callsign, log, on_state, on_dv)
        self.protocol = 'dplus'
        self.local_module = local_module
        self.remote = None
        self.tx_body = None
        self.tx_stream = None
        self.tx_count = 0

    def request(self, target, now):
        module_field(target)
        if target[:6] not in self.hosts:
            self.log('Reflector host not found: ' + target[:6])
            return False
        self.close()
        self.target = target
        self.protocol, self.remote, self.port = self.hosts[target[:6]]
        self.backoff, self.retry_at = 2.0, now
        self._state('waiting', now)
        return True

    @property
    def wire(self):
        return wire_target(self.target, self.protocol)

    def close(self, notify=True):
        if self.protocol == 'dplus':
            super().close(notify)
        else:
            if self.sock is not None:
                if notify and self.target:
                    try:
                        packet = legacy_disconnect(self.callsign, self.local_module, self.wire, self.protocol)
                        self.sock.send(packet)
                        self.sock.send(packet)
                    except OSError:
                        pass
                self.sock.close()
                self.sock = None
            self.state = 'idle'
        self.tx_body, self.tx_stream, self.tx_count = None, None, 0

    def fail(self, reason, now, retry=True):
        self.log('{}: {}'.format(self.protocol, reason))
        self.close()
        if retry and self.target:
            self.retry_at = now + self.backoff
            self.backoff = min(60.0, self.backoff * 2)
            self._state('waiting', now)
            self.log('Retry in {:.0f}s'.format(self.retry_at - now))
        else:
            self._state('refused', now)

    def raw_send(self, packet, now):
        return super().send(packet, now)

    def tick(self, now, allow_connect=True):
        if self.state == 'waiting' and now >= self.retry_at and allow_connect:
            try:
                self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                self.sock.setblocking(False)
                self.sock.connect((self.remote, self.port))
                self.log('{} connecting {} via {}:{} (wire {})'.format(
                    self.protocol, self.target, *self.sock.getpeername(), self.wire))
                self.deadline, self.next_send = now + 8, now + 1
                self._state('challenge' if self.protocol == 'dplus' else 'linking', now)
                self.raw_send(CONNECT if self.protocol == 'dplus' else
                              legacy_connect(self.callsign, self.local_module, self.wire, self.protocol), now)
            except OSError as exc:
                self.fail('connect: {}'.format(exc), now)
            return
        if self.protocol == 'dplus':
            super().tick(now, allow_connect=False)
            return
        if self.state == 'linking':
            if now >= self.deadline:
                self.fail('handshake timeout', now)
            elif now >= self.next_send:
                self.next_send = now + 2
                self.raw_send(legacy_connect(self.callsign, self.local_module, self.wire, self.protocol), now)
        elif self.linked:
            if now - self.last_rx > 30:
                self.fail('keepalive timeout', now)
            elif now >= self.next_send:
                self.next_send = now + (2 if self.protocol == 'dcs' else 3)
                self.raw_send(legacy_poll(self.callsign, self.local_module, self.wire, self.protocol), now)

    def send(self, data, now):
        # DPlus control messages and REF DV are unchanged.
        if self.protocol == 'dplus':
            return self.raw_send(data, now)
        if self.state != 'rw' or self.sock is None:
            return False
        if len(data) == 58 and data[2:6] == b'DSVT':
            # Session engine uses its public target name, but network must use the wire identity.
            body = data[17:56]
            body = body[:3] + module_field(self.wire) + body[11:]
            data = data[:17] + body + crc16(body)
            if self.protocol == 'dcs':
                sid = int.from_bytes(data[14:16], 'little')
                if self.tx_stream != sid:
                    self.tx_count = 0
                self.tx_body, self.tx_stream = body, sid
                return True  # DCS repeats the header in every voice packet, no standalone header.
        if self.protocol == 'dextra':
            return self.raw_send(dextra_packet(data), now)
        if len(data) not in (29, 32) or self.tx_body is None:
            return False
        sid = int.from_bytes(data[14:16], 'little')
        if sid != self.tx_stream:
            return False
        end = bool(data[16] & 0x40)
        # Suppress an empty PTT on DCS; do not open a public stream with an EOT alone.
        if end and not self.tx_count:
            self.tx_body, self.tx_stream = None, None
            return True
        packet = dcs_packet(self.tx_body, sid, data[16] & 0x1f,
                            data[17:29], self.tx_count, end)
        ok = self.raw_send(packet, now)
        if ok:
            self.tx_count += 1
            if end:
                self.tx_body, self.tx_stream, self.tx_count = None, None, 0
        return ok

    def handle(self, data, now):
        if self.protocol == 'dplus':
            super().handle(data, now)
            return
        local = self.callsign.ljust(8).encode('ascii')
        lm, rm = self.local_module.encode('ascii'), self.target[6].encode('ascii')
        if len(data) == 14 and data[:8] == local and data[8:9] == lm and data[13:] == b'\0':
            status = data[10:13]
            if self.state == 'linking' and status == b'ACK' and data[9:10] == rm:
                self.last_rx, self.next_send, self.backoff = now, now, 2.0
                self._state('rw', now)
                self.log('{} linked {} (ACK)'.format(self.protocol, self.target))
            elif status == b'NAK' and data[9:10] in (rm, b' ') and (self.linked or self.state == 'linking'):
                self.fail('link refused (NAK)', now, retry=False)
            return
        if not self.linked:
            return
        if data == b'DISCONNECTED' or (len(data) in (11, 19) and
                (data[:10] == local + lm + b' ' or data[:10] == local + lm + b'\0' or
                 (len(data) == 11 and data == b' '*10 + b'\0'))):
            self.fail('server disconnected', now)
            return
        # Validate keepalive identity as well as length; accept server prefix variants for XLX.
        bases = {self.wire[:6].encode('ascii'), self.target[:6].encode('ascii')}
        if self.target.startswith('XLX'):
            bases.add(('XLX' + self.target[3:6]).encode('ascii'))
        if self.protocol == 'dextra' and len(data) == 9 and data[:6] in bases:
            self.last_rx = now
            return
        if self.protocol == 'dcs' and len(data) in (9, 17, 22) and data[:6] in bases:
            if len(data) == 9 or (data[7:8] == rm and data[9:16].strip(b' \0') == self.callsign.encode('ascii')):
                self.last_rx = now
            return
        if self.protocol == 'dextra' and len(data) in (56, 27) and data[:4] == b'DSVT':
            decoded = decode_dv(bytes((len(data)+2, 0x80)) + data)
            if decoded:
                self.last_rx = now
                self.on_dv(decoded, now)
        elif self.protocol == 'dcs' and len(data) == 100 and data[:4] == b'0001':
            body = data[4:43]
            sid = int.from_bytes(data[43:45], 'little')
            seq = data[45]
            if not sid or seq & 0xa0 or (seq & 0x1f) > 20 or not all(32 <= b <= 126 for b in body[3:]):
                return
            # Every DCS datagram carries routing; reject wrong-module frames even
            # if they collide with an already active stream ID.
            routes = (module_field(self.wire), module_field(self.target))
            if not any(route in (body[3:11], body[11:19]) for route in routes):
                return
            self.last_rx = now
            if seq & 0x40:
                self.on_dv(('end', sid, seq & 0x1f), now)
            else:
                # Embedded header enables late entry; never open on an EOT alone.
                self.on_dv(('header', sid, body), now)
                self.on_dv(('voice', sid, (seq & 0x1f, data[46:58])), now)
