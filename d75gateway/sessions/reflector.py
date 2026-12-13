"""REF and multi-protocol radio/network session state machines."""

from collections import deque
from time import time as wall_time
import re
import secrets
from d75gateway.platform_io import monotonic, next_voice_due

from d75gateway.hosts import REF_RE
from d75gateway.mmdvm import EOT, FrameParser, HEADER_GAP, NULL_SLOW, SILENCE, SYNC, VOICE_INTERVAL, crc16, frame
from d75gateway.protocols.dplus import DPlusLink, reflector_field, tx_end, tx_header, tx_voice
from d75gateway.protocols.legacy import module_field
from d75gateway.protocols.multi import MultiLink
from d75gateway.sessions.local import Session


class RefSession(Session):
    def __init__(self, bank, callsign, send, log, hosts, target=None, enable_tx=False,
                 startup=True, local_module='C', max_echo_seconds=30, port=20001):
        super().__init__(bank, callsign, send, log, False, startup, local_module, max_echo_seconds)
        self.link = DPlusLink(hosts, callsign, log, self.state_change, self.network_dv, port)
        self.target = target
        self.enable_tx = enable_tx
        self.wire = FrameParser()
        self.tx_id, self.tx_seq, self.tx_hdr = None, 0, None
        self.tx_started = self.tx_last = 0.0
        self.recent_tx = deque(maxlen=16)
        self.rx_id, self.rx_next_seq = None, None
        self.rx_header = None
        self.rx_buf = deque()
        self.rx_due = self.rx_last = 0.0
        self.rx_ended = False
        self.rx_end_reason = 'end'
        self.metrics = None
        self.history = None  # Optional in-memory observer, installed by the runner.
        self.live_rx = self.live_tx = None  # Independent of persistent history.
        self.last_report = None
        self.status_pending = None
        self.status_frames = None

    def _live_stream(self, body, direction, now):
        # D-STAR header: flags, RPT2, RPT1, YOUR, MY, MY2. No slow data.
        def field(start, stop):
            return body[start:stop].decode('ascii', errors='replace').strip()
        return dict(direction=direction, callsign=field(27, 35), suffix=field(35, 39),
                    destination=field(19, 27), rpt1=field(11, 19), rpt2=field(3, 11),
                    reflector=self.link.target, protocol=getattr(self.link, 'protocol', 'dplus'),
                    started_at=wall_time(), started_monotonic=now, voice_frames=0)

    def current_station(self, now):
        # Only the runner reads/mutates session state. Publish a detached snapshot.
        record = self.live_tx if self.tx_id is not None else self.live_rx if self.rx_id is not None else None
        if record is None or not self.link.linked or record['reflector'] != self.link.target:
            return None
        result = dict(record)
        result['elapsed_seconds'] = round(max(0., now - result.pop('started_monotonic')), 1)
        return result

    def say(self, event, reflector, now):
        super().say(event, reflector, now)
        if self.bank is not None:
            self.status_frames = self.queued[0]

    def invalidate_status(self):
        # Cancel outdated link announcements without deleting local Echo.
        if self.status_frames is not None:
            if self.queued and self.queued[0] is self.status_frames:
                self.queued = None
            if self.playing is self.status_frames:
                self.playing = None
                self.send(EOT)
            self.status_frames = None

    def start(self, now):
        self.log('Radio connected; REF network mode; TX ' + ('enabled' if self.enable_tx else 'disabled'))
        if self.target:
            self.link.request(self.target, now)
        elif self.startup:
            self.say('notlinked', None, now + 0.5)

    def state_change(self, state, target, now):
        if self.metrics:
            self.metrics.link(state, now)
        if state in ('waiting', 'idle', 'refused', 'rw', 'ro'):
            self.invalidate_status()
            self.status_pending = None
        if state not in ('rw', 'ro'):
            if self.history:
                self.history.end('TX', now, 'link_lost')
            self.tx_id = None
            self.live_tx = None
            self.end_network_rx(now, 'link_lost')
        if state in ('rw', 'ro'):
            self.last_report = 'linked'
            self.status_pending = ('linked', target) if self.startup else None
            # no claim that the REF module has a separate ACK: DPlus ACK is
            # server login; module is selected via outgoing DSVT routing.
            if state == 'ro':
                self.log('Server read-only: network TX blocked')
        elif state == 'refused' or state == 'idle':
            self.status_pending = ('notlinked', None)
            self.last_report = 'notlinked'
        elif state == 'waiting':
            # Announce loss only once, rather than on every retry.
            if self.last_report == 'linked' or (self.link.backoff > 2 and self.last_report != 'notlinked'):
                self.status_pending = ('notlinked', None)
                self.last_report = 'notlinked'

    def end_network_rx(self, now=None, reason='interrupted'):
        audio = getattr(getattr(self, 'web', None), 'audio', None)
        if audio and self.rx_id is not None:
            audio.flush()
        self.live_rx = None
        if self.history:
            self.history.end('RX', monotonic() if now is None else now, reason)
        if self.rx_id is not None and self.rx_header is None:
            self.send(EOT)
        self.rx_id, self.rx_header, self.rx_next_seq = None, None, None
        self.rx_buf.clear()
        if self.metrics:
            self.metrics.reset_stream()
        self.rx_ended = False

    def end_tx(self, now, reason='end'):
        if self.history:
            self.history.end('TX', now, reason)
        stream = self.tx_id
        self.tx_id = None
        self.live_tx = None
        if stream is not None and self.link.state == 'rw':
            self.link.send(tx_end(stream, self.tx_seq), now)
            self.log('Network TX end')

    def begin_tx(self, packet, now):
        if self.link.state != 'rw' or not self.enable_tx:
            self.log('Network TX blocked (requires --enable-tx and server link acceptance)')
            return
        if self.rx_id is not None:
            self.log('Network TX blocked: reflector RX active')
            return
        sid = secrets.randbelow(65535) + 1
        while sid in self.recent_tx:
            sid = secrets.randbelow(65535) + 1
        try:
            hdr = tx_header(packet, self.link.target, self.callsign, self.local_module, sid)
        except ValueError as exc:
            self.log('Network TX blocked: ' + str(exc))
            return
        self.tx_id, self.tx_seq, self.tx_hdr = sid, 0, hdr
        self.tx_started = self.tx_last = now
        self.recent_tx.append(sid)
        for _ in range(5):
            if not self.link.send(hdr, now):
                break
        if self.tx_id is not None:
            self.live_tx = self._live_stream(hdr[17:56], 'TX', now)
            if self.history:
                self.history.begin('TX', self.callsign, self.link.target,
                                   getattr(self.link, 'protocol', 'dplus'), now)
            self.log('Network TX start: ' + self.link.target)

    def feed(self, chunk, now):
        for packet in self.wire.feed(chunk):
            cmd = packet[2]
            if cmd == 0x10:
                was_busy = self.rx_id is not None
                self.end_network_rx(now, 'interrupted')
                self.end_tx(now, 'interrupted')
                super().feed(packet, now)
                if self.urcall == 'CQCQCQ  ':
                    if was_busy:
                        self.log('Network TX blocked: PTT during network RX')
                    else:
                        self.begin_tx(packet, now)
            elif cmd == 0x11:
                if not self.receiving:
                    self.end_network_rx(now, 'interrupted')
                super().feed(packet, now)
                if self.tx_id is not None and len(packet) == 15:
                    if now - self.tx_started >= 180:
                        self.end_tx(now, 'time_limit')
                    else:
                        sid, seq = self.tx_id, self.tx_seq
                        if seq == 0 and now > self.tx_started + 0.3:
                            if not self.link.send(self.tx_hdr, now):
                                continue
                        if self.link.send(tx_voice(sid, seq, packet[3:]), now):
                            self.tx_seq, self.tx_last = (seq + 1) % 21, now
                            if self.live_tx is not None:
                                self.live_tx['voice_frames'] += 1
                            if self.history:
                                self.history.voice('TX')
                            if self.metrics:
                                self.metrics.sent += 1
            else:
                if cmd in (0x12, 0x13):
                    self.end_tx(now, 'end' if cmd == 0x13 else 'radio_lost')
                if cmd == 0x7f:
                    self.end_network_rx(now, 'radio_error')
                super().feed(packet, now)

    def handle_command(self, urcall, recorded, now):
        if urcall == '       E':
            super().handle_command(urcall, recorded, now)
        elif urcall == '       I':
            self.log('Info: {} {}'.format(self.link.state, self.link.target))
            self.say('linked' if self.link.linked else 'notlinked',
                     self.link.target if self.link.linked else None, now + .25)
        elif urcall == '       U':
            self.target = None
            self.link.unlink(now)
        elif urcall and re.fullmatch(r'(REF|XRF|DCS|XLX)[0-9]{3}[A-Z]L', urcall):
            target = urcall[:7]
            if not REF_RE.fullmatch(target) or target[:6] not in self.link.hosts:
                self.log('Unsupported or unknown reflector (v0.4 REF only): ' + target)
                self.say('linked' if self.link.linked else 'notlinked',
                         self.link.target if self.link.linked else None, now + .25)
            else:
                self.target = target
                self.link.request(target, now)
        elif urcall != 'CQCQCQ  ':
            self.log('URCALL ignored; only CQ and local control commands are supported')

    def network_dv(self, decoded, now):
        kind, sid, value = decoded
        if not self.link.linked or self.receiving or self.tx_id is not None or sid in self.recent_tx:
            return
        if kind == 'header':
            if self.rx_id is not None:
                return  # Duplicate header or another station while busy.
            target = reflector_field(self.link.target)
            if target not in (value[3:11], value[11:19]):
                return  # DPlus modules selected by routing, not login.
            if value[27:35].strip() == self.callsign.encode('ascii'):
                return
            # Remote conversation takes priority over a local announcement.
            # Preserve an as-yet-unplayed local response for when RX ends.
            pending = self.queued
            self.stop_audio()
            self.queued = pending
            self.rx_id, self.rx_last, self.rx_due = sid, now, now + .06
            self.rx_header = frame(0x10, value + crc16(value))
            self.rx_next_seq, self.rx_ended = None, False
            self.rx_end_reason = 'end'
            self.rx_buf.clear()
            if self.metrics:
                self.metrics.reset_stream()
            self.live_rx = self._live_stream(value, 'RX', now)
            source = value[27:35].decode('ascii', errors='replace').strip()
            if self.history:
                self.history.begin('RX', source, self.link.target,
                                   getattr(self.link, 'protocol', 'dplus'), now)
            self.log('Network RX start: {} via {}'.format(source, self.link.target))
        elif sid == self.rx_id and not self.rx_ended:
            self.rx_last = now
            if kind == 'end':
                self.rx_ended = True
            elif kind == 'voice':
                seq, payload = value
                gap = (seq - self.rx_next_seq) % 21 if self.rx_next_seq is not None else 0
                if self.metrics:
                    self.metrics.voice_received(seq, gap, now)
                if self.rx_next_seq is not None:
                    if gap > 3:
                        return  # Late/duplicate or large sequence jump.
                    for i in range(gap):
                        n = (self.rx_next_seq + i) % 21
                        self.rx_buf.append(frame(0x11, SILENCE + (SYNC if n == 0 else NULL_SLOW)))
                self.rx_next_seq = (seq + 1) % 21
                self.rx_buf.append(frame(0x11, payload))
                if self.live_rx is not None:
                    self.live_rx['voice_frames'] += 1
                if self.history:
                    self.history.voice('RX')
                if self.metrics:
                    self.metrics.buffered(len(self.rx_buf))
                if len(self.rx_buf) > 30:
                    if self.metrics:
                        self.metrics.overruns += 1
                    self.log('Network RX buffer overrun ({} queued frames); abort stream'.format(len(self.rx_buf)))
                    self.end_network_rx(now, 'overrun')

    def tick(self, now):
        self.link.tick(now, allow_connect=not self.receiving and self.rx_id is None and self.playing is None)
        if self.tx_id is not None and (now - self.tx_last > 2.0 or now - self.tx_started > 180):
            self.end_tx(now, 'time_limit' if now - self.tx_started > 180 else 'timeout')
        if self.rx_id is not None:
            if now - self.rx_last > 1.0 and not self.rx_ended:
                self.rx_ended = True
                self.rx_end_reason = 'timeout'
            if now >= self.rx_due:
                if self.rx_header is not None:
                    if self.rx_buf:
                        self.send(self.rx_header)
                        self.rx_header = None
                        self.rx_due = now + HEADER_GAP
                    elif self.rx_ended:
                        self.end_network_rx(now, self.rx_end_reason)
                    else:
                        self.rx_due = now + .01
                elif self.rx_buf:
                    packet = self.rx_buf.popleft()
                    self.send(packet)
                    audio = getattr(getattr(self, 'web', None), 'audio', None)
                    if audio and audio.enabled:
                        audio.offer(packet[3:12])
                    if self.metrics:
                        self.metrics.played_frame(now)
                    self.rx_due = next_voice_due(self.rx_due, now, VOICE_INTERVAL)
                elif self.rx_ended:
                    self.end_network_rx(now, self.rx_end_reason)
                    self.log('Network RX end')
                else:
                    if self.metrics:
                        self.metrics.underrun()
                    self.rx_due = now + .01
            return
        if self.status_pending and not self.receiving and not self.queued and not self.playing:
            event, target = self.status_pending
            self.status_pending = None
            self.say(event, target, now + .25)
        super().tick(now)

    def timeout(self, now):
        # Avoid a busy loop if waiting for data/EOT while a local response is queued.
        if self.rx_id is not None:
            return max(.001, min(.02, self.rx_due - now))
        return min(.02, super().timeout(now))

    def shutdown(self, now):
        self.end_tx(now, 'disconnected')
        self.link.close()
        self.end_network_rx(now, 'disconnected')
        self.stop_audio()


class MultiSession(RefSession):
    def __init__(self, bank, callsign, send, log, hosts, target=None, enable_tx=False,
                 startup=True, local_module='C', max_echo_seconds=30):
        super().__init__(bank, callsign, send, log, hosts, target, enable_tx,
                         startup, local_module, max_echo_seconds)
        self.link = MultiLink(hosts, callsign, log, self.state_change, self.network_dv, local_module)

    def start(self, now):
        self.log('Radio connected; multi-reflector mode; TX ' + ('enabled' if self.enable_tx else 'disabled'))
        if self.target:
            self.link.request(self.target, now)
        elif self.startup:
            self.say('notlinked', None, now+.5)

    def handle_command(self, urcall, recorded, now):
        if urcall and re.fullmatch(r'(REF|XRF|DCS|XLX)[0-9]{3}[A-Z]L', urcall):
            target = urcall[:7]
            if target[:6] not in self.link.hosts:
                self.log('Unknown reflector: ' + target + '; keeping current link')
                self.say('linked' if self.link.linked else 'notlinked',
                         self.link.target if self.link.linked else None, now+.25)
            else:
                self.target = target
                self.link.request(target, now)
        else:
            super().handle_command(urcall, recorded, now)

    def network_dv(self, decoded, now):
        kind, sid, body = decoded
        if kind == 'header' and self.link.target and self.link.protocol != 'dplus':
            # Translate only exact matching wire routing; do not accept a different module.
            display = module_field(self.link.target)
            wire = module_field(self.link.wire)
            if wire != display:
                body = body[:3] + (display if body[3:11] == wire else body[3:11]) + (
                    display if body[11:19] == wire else body[11:19]) + body[19:]
            decoded = kind, sid, body
        super().network_dv(decoded, now)
