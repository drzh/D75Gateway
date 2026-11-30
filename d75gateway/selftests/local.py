"""Local session regression checks (9)."""

from d75gateway.audio import announcement
from d75gateway.mmdvm import EOT, LOST, NULL_SLOW, SILENCE, SYNC, frame, make_header
from d75gateway.selftests.common import test_header
from d75gateway.sessions.local import Session


def self_test(bank, callsign, local_module):
    checks = []
    sent, messages = [], []
    s = Session(bank, callsign, sent.append, messages.append, demo=False,
                startup=False, local_module=local_module)
    def ptt(urcall, voices=(), start=1.0):
        wire = test_header(callsign, urcall) + b''.join(voices) + EOT
        # Force arbitrary split boundaries including header and voice frames.
        for i in range(0, len(wire), 7):
            s.feed(wire[i:i+7], start)
    def drain(start):
        now = start
        while (s.queued or s.playing) and now < start + 70:
            s.tick(now)
            now += 0.001
        assert not s.queued and not s.playing
    voices = [frame(0x11, SILENCE + (SYNC if i == 0 else NULL_SLOW)) for i in range(4)]
    ptt('       E', voices)
    drain(1.0)
    assert sent == [make_header(callsign, local_module)] + voices + [EOT]
    checks.append('Fragmented RFCOMM input and exact Echo replay')
    sent.clear()
    ptt('       I', start=10)
    drain(10)
    expected, _ = announcement(bank, 'notlinked', None, callsign, local_module)
    assert sent == expected
    checks.append('Info produces real offline status')
    sent.clear()
    ptt('XLX002AL', start=20)
    drain(20)
    assert sent == expected and s.simulated is None
    checks.append('Offline link commands never claim a real connection')
    sent.clear()
    s.demo = True
    ptt('XLX002AL', start=30)
    drain(30)
    demo, _ = announcement(bank, 'linked', 'XLX002A', callsign, local_module)
    assert sent == demo and s.simulated == 'XLX002A'
    checks.append('Explicit demo mode, native XLX URCALL parsing')
    sent.clear()
    ptt('       U', start=40)
    drain(40)
    assert sent == expected and s.simulated is None
    checks.append('Unlink resets simulated state')
    sent.clear()
    ptt('       I', start=50)
    s.tick(50.25)
    assert len(sent) == 1 and sent[0][2] == 0x10
    # New PTT interrupts playback without losing the new header.
    s.feed(test_header(callsign, '       E'), 50.26)
    assert sent[-1] == EOT and s.urcall == '       E' and s.receiving
    s.feed(voices[0] + EOT, 50.30)
    drain(50.30)
    assert sent[-3:] == [make_header(callsign, local_module), voices[0], EOT]
    checks.append('PTT interrupts playback and new Echo is preserved')
    sent.clear()
    s.feed(test_header(callsign, '       E') + voices[0], 60)
    s.tick(62.1)
    assert not s.receiving and s.queued is None and not sent
    checks.append('Missing EOT timeout discards incomplete recording')
    s.feed(b'\x00\xe0\x02' + test_header(callsign, '       E'), 70)
    s.feed(frame(LOST), 70.01)
    assert not s.receiving and s.queued is None
    checks.append('Parser resync and lost-signal handling')
    # Verify scheduled gaps and prohibit catch-up bursts.
    sent.clear()
    ptt('       E', voices, start=80)
    s.tick(80.25)
    s.tick(80.28)
    assert len(sent) == 1
    s.tick(80.301)
    assert len(sent) == 2
    s.tick(80.310)
    assert len(sent) == 2
    s.tick(80.3211)
    assert len(sent) == 3
    s.tick(81)
    assert sent[-1] == EOT and s.playing is None
    checks.append('50ms header gap, 20ms pacing and overrun abort')
    for check in checks:
        print('PASS: ' + check)
    print('{} offline checks passed; no Bluetooth or network connection.'.format(len(checks)))
