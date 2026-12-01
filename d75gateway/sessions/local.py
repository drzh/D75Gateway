"""Local radio session, Echo and paced audio playback."""

import re

from d75gateway.audio import announcement
from d75gateway.platform_io import next_voice_due
from d75gateway.mmdvm import EOT, FrameParser, HEADER_GAP, LOST, VOICE_INTERVAL, crc16, make_header, validate


class Session:
    """Pure session state, paced by a monotonic clock supplied by the caller."""
    def __init__(self, bank, callsign, send, log, demo=False, startup=True,
                 local_module='C', max_echo_seconds=30):
        self.bank, self.callsign, self.send, self.log = bank, callsign, send, log
        self.demo, self.startup, self.local_module = demo, startup, local_module
        self.max_echo = max_echo_seconds * 50
        self.simulated = None
        self.parser = FrameParser()
        self.receiving = False
        self.urcall = None
        self.recorded = []
        self.last_rx = 0.0
        self.queued = None
        self.playing = None
        self.next_at = 0.0
        self.index = 0

    def start(self, now):
        self.log('Radio connected; OFFLINE LOCAL MODE (no reflector connection)')
        if self.startup:
            self.say('notlinked', None, now + 0.5)

    def queue(self, packets, now):
        self.queued = (packets, now)

    def say(self, event, reflector, now):
        if self.bank is None:
            self.log('Local voice unavailable; status: {} {}'.format(event, reflector or ''))
            return
        packets, tokens = announcement(self.bank, event, reflector,
                                        self.callsign, self.local_module)
        validate(packets)
        self.log('Local announcement: ' + ' '.join(tokens))
        self.queue(packets, now)

    def stop_audio(self):
        self.queued = None
        if self.playing is not None:
            self.playing = None
            self.send(EOT)
            self.log('Local playback interrupted')

    def clear_rx(self):
        self.receiving = False
        self.urcall = None
        self.recorded = []

    def feed(self, chunk, now):
        for packet in self.parser.feed(chunk):
            cmd = packet[2]
            if cmd == 0x10:
                self.stop_audio()
                self.clear_rx()
                self.receiving, self.last_rx = True, now
                if len(packet) != 44 or crc16(packet[3:-2]) != packet[-2:]:
                    self.log('Ignoring invalid D-STAR header')
                    continue
                try:
                    self.urcall = packet[22:30].decode('ascii')
                except UnicodeError:
                    self.urcall = None
                self.log('Radio URCALL: {!r}'.format(self.urcall))
            elif cmd == 0x11:
                # Activity with a missing header must still inhibit playback.
                if not self.receiving:
                    self.stop_audio()
                    self.receiving = True
                    self.urcall = None
                self.last_rx = now
                if (self.urcall == '       E' and len(packet) == 15
                        and len(self.recorded) < self.max_echo):
                    self.recorded.append(packet)
            elif cmd == 0x13:
                if len(packet) == 3 and self.receiving:
                    command, recorded = self.urcall, self.recorded
                    self.clear_rx()
                    self.handle_command(command, recorded, now)
            elif cmd == LOST:
                if self.receiving:
                    self.clear_rx()
                    self.log('Radio signal lost; discarded incomplete command')
            elif cmd == 0x7f:
                self.log('MMDVM NAK: ' + packet[3:].hex())
                self.stop_audio()

    def handle_command(self, urcall, recorded, now):
        ready = now + 0.25  # conservative gap after PTT release
        if urcall == '       E':
            if recorded:
                packets = [make_header(self.callsign, self.local_module)]
                packets.extend(recorded)
                packets.append(EOT)
                self.log('Echo: {} frames ({:.2f} s)'.format(
                    len(recorded), len(recorded) * 0.02))
                self.queue(packets, ready)
            else:
                self.log('Empty Echo; no playback')
        elif urcall == '       I':
            self.say('linked' if self.simulated else 'notlinked', self.simulated, ready)
        elif urcall == '       U':
            self.simulated = None
            self.say('notlinked', None, ready)
        elif urcall and re.fullmatch(r'(REF|XRF|DCS|XLX)[0-9]{3}[A-Z]L', urcall):
            if self.demo:
                self.simulated = urcall[:7]
                self.log('SIMULATION ONLY: ' + self.simulated + ' (not a real link)')
                self.say('linked', self.simulated, ready)
            else:
                self.log('Link request rejected: no network reflector support in local mode')
                self.say('notlinked', None, ready)
        else:
            self.log('Voice/command ignored in offline local mode')

    def tick(self, now):
        if self.receiving and now - self.last_rx > 2.0:
            self.clear_rx()
            self.log('RX timeout; discarded incomplete transmission')
        if self.receiving:
            return
        if self.playing is None:
            if self.queued is None or now < self.queued[1]:
                return
            self.playing = self.queued[0]
            self.queued = None
            self.index = 0
            self.next_at = now
        if now < self.next_at:
            return
        if self.index and now - self.next_at > 0.15:
            self.log('Playback timing overrun; aborting instead of sending a burst')
            self.stop_audio()
            return
        packet = self.playing[self.index]
        self.send(packet)
        self.index += 1
        if self.index == len(self.playing):
            self.playing = None
            self.log('Local playback finished')
        else:
            self.next_at = (now + HEADER_GAP if self.index == 1 else
                            next_voice_due(self.next_at, now, VOICE_INTERVAL))

    def timeout(self, now):
        due = [now + 0.2]
        if self.receiving:
            due.append(self.last_rx + 2.001)
        elif self.playing is not None:
            due.append(self.next_at)
        elif self.queued is not None:
            due.append(self.queued[1])
        return max(0, min(due) - now)
