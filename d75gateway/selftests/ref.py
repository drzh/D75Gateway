"""DPlus loopback regression checks (11)."""

from pathlib import Path
import socket
import tempfile

from d75gateway.audio import announcement
from d75gateway.hosts import load_hosts
from d75gateway.mmdvm import EOT, NULL_SLOW, SILENCE, SYNC, crc16, frame, make_header
from d75gateway.protocols.dplus import CONNECT, DISCONNECT, END_PATTERN, POLL, RESULT_PREFIX, decode_dv, login_packet, tx_end, tx_header, tx_voice
from d75gateway.selftests.common import test_header
from d75gateway.sessions.reflector import RefSession


def ref_self_test(bank, callsign, local_module):
    checks = []
    radio_out, logs = [], []
    target = 'REF030C'
    own = test_header(callsign, 'CQCQCQ  ')
    hdr = tx_header(own, target, callsign, local_module, 0x1234)
    assert len(hdr) == 58 and hdr[:17] == bytes.fromhex('3a 80 44 53 56 54 10 00 00 00 20 00 02 01 34 12 80')
    assert hdr[20:28] == b'REF030 C' and hdr[28:36] == (callsign.ljust(7) + local_module).encode()
    assert crc16(hdr[17:56]) == hdr[56:58]
    assert login_packet(callsign) == b'\x1c\xc0\x04\x00' + callsign.encode().ljust(16,b'\0') + b'DV019999'
    checks.append('DPlus login and 58-byte DSVT header/routing/CRC')
    v = tx_voice(0x1234, 0, SILENCE + b'GPS')
    assert len(v) == 29 and v[17:] == SILENCE + SYNC
    assert tx_voice(0x1234, 1, SILENCE + b'GPS')[26:] == NULL_SLOW
    end = tx_end(0x1234, 1)
    assert len(end) == 32 and end[16] == 0x41 and end[-6:] == END_PATTERN
    assert decode_dv(v) == ('voice', 0x1234, (0,SILENCE + SYNC))
    assert decode_dv(end) == ('end', 0x1234, 1)
    assert decode_dv(b'bad') is None and decode_dv(v[:-1]) is None
    checks.append('29-byte voice, 32-byte EOT and invalid packet rejection; TX slow data suppressed')
    with tempfile.TemporaryDirectory() as folder:
        Path(folder,'dplus.txt').write_text('# comment\nREF030 127.0.0.1\tL\nXLX002 1.1.1.1\nREF001\tlocalhost # comment\n')
        hosts = load_hosts(folder)
        assert hosts == {'REF030':'127.0.0.1','REF001':'localhost'}
    checks.append('Pi-Star host file parsing, REF-only filter')
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as server:
        server.bind(('127.0.0.1',0))
        server.settimeout(1)
        port = server.getsockname()[1]
        def session(enable_tx):
            return RefSession(bank,callsign,radio_out.append,logs.append,hosts,target,enable_tx,False,local_module,30,port)
        def recv():
            return server.recvfrom(2048)
        def handshake(s, now, status=b'OKRW'):
            s.start(now)
            s.tick(now)
            p, peer = recv()
            assert p == CONNECT and s.link.state == 'challenge'
            server.sendto(CONNECT,peer)
            s.link.receive(now+.01)
            p, peer2 = recv()
            assert p == login_packet(callsign) and peer2 == peer
            server.sendto(RESULT_PREFIX + status,peer)
            s.link.receive(now+.02)
            assert s.link.state == ('rw' if status == b'OKRW' else 'ro' if status == b'OKRO' else 'refused')
            if s.link.linked:
                s.tick(now+.03)
                assert recv()[0] == POLL
            return peer
        def drain_packets(s, start):
            now = start
            while (s.queued or s.playing or s.status_pending or s.rx_id is not None) and now < start+15:
                s.tick(now)
                now += .001
            assert not (s.queued or s.playing or s.status_pending or s.rx_id is not None)
        def assert_no_datagram():
            server.setblocking(False)
            try:
                try:
                    packet, _ = server.recvfrom(2048)
                    raise AssertionError('unexpected UDP data: '+packet.hex())
                except BlockingIOError:
                    pass
            finally:
                server.settimeout(1)
        def clear_disconnect(s, now):
            s.shutdown(now)
            assert recv()[0] == DISCONNECT
            assert recv()[0] == DISCONNECT
        s = session(False)
        peer = handshake(s, 100)
        checks.append('Actual UDP loopback connect/challenge/login/OKRW/poll')
        # Send a burst through UDP: duplicate headers, one wrong module, two voice frames with a gap.
        remote = 'W1AW' if callsign != 'W1AW' else 'N0CALL'
        rh = tx_header(test_header(remote,'CQCQCQ  '),target,remote,'B',111)
        wrong = tx_header(test_header(remote,'CQCQCQ  '),'REF030A',remote,'B',112)
        for p in (wrong, rh,rh,tx_voice(111,0,SILENCE+SYNC),tx_voice(111,2,SILENCE+NULL_SLOW),tx_end(111,3)):
            server.sendto(p,peer)
        s.link.receive(100.1)
        # do not drain future time too far, otherwise periodic poll packets will be emitted
        drain_packets(s,100.1)
        assert len(radio_out) == 5 and radio_out[0][30:38].strip() == remote.encode() and radio_out[-1] == EOT
        assert radio_out[1][3:] == SILENCE+SYNC and radio_out[2][3:] == SILENCE+NULL_SLOW
        assert_no_datagram()
        checks.append('Remote RX, duplicate header, module filtering, gap fill, local paced playback')
        s.feed(own+frame(0x11,SILENCE+SYNC)+EOT,100.5)
        assert_no_datagram()
        # Echo and status are local even with live UDP session.
        radio_out.clear()
        s.feed(test_header(callsign,'       E')+frame(0x11,SILENCE+SYNC)+EOT,100.6)
        drain_packets(s,100.6)
        assert radio_out == [make_header(callsign,local_module),frame(0x11,SILENCE+SYNC),EOT]
        assert_no_datagram()
        checks.append('Listen-only gate and local Echo isolation')
        clear_disconnect(s,101.0)
        s = session(True)
        peer = handshake(s,200,b'OKRO')
        s.feed(own+frame(0x11,SILENCE+SYNC)+EOT,200.1)
        assert_no_datagram()
        checks.append('OKRO prevents TX even with --enable-tx')
        clear_disconnect(s,200.2)
        s = session(True)
        peer = handshake(s,300)
        s.feed(own,300.1)
        h = [recv()[0] for _ in range(5)]
        assert all(p==h[0] for p in h)
        sid = int.from_bytes(h[0][14:16],'little')
        s.feed(frame(0x11,SILENCE+SYNC),300.12)
        s.feed(frame(0x11,SILENCE+NULL_SLOW)+EOT,300.14)
        assert recv()[0] == tx_voice(sid,0,SILENCE+SYNC)
        assert recv()[0] == tx_voice(sid,1,SILENCE+NULL_SLOW)
        assert recv()[0] == tx_end(sid,2)
        s.feed(test_header(callsign,'       I')+EOT,300.2)
        assert_no_datagram()
        s.feed(test_header(callsign,'XLX002AL')+EOT,300.3)
        assert s.link.target == target and s.link.linked
        assert_no_datagram()
        checks.append('Enabled CQ TX: five headers, voice sequence, EOT; commands never forwarded')
        # Clear previously queued local response before checking keepalive timeout.
        s.stop_audio()
        s.tick(331)
        assert s.link.state == 'waiting' and s.link.sock is None and s.link.retry_at == 333
        assert recv()[0] == DISCONNECT and recv()[0] == DISCONNECT
        s.tick(333)
        assert recv()[0] == CONNECT and s.link.state == 'challenge'
        s.link.unlink(333.1)
        assert recv()[0] == DISCONNECT and recv()[0] == DISCONNECT
        s.tick(500)
        assert s.link.sock is None and s.link.state == 'idle'
        assert_no_datagram()
        checks.append('Keepalive timeout, retry, explicit unlink cancels reconnect')
        s = session(True)
        handshake(s,600,b'BUSY')
        assert recv()[0] == DISCONNECT and recv()[0] == DISCONNECT
        s.tick(1000)
        assert s.link.state == 'refused' and not s.link.linked and s.link.sock is None
        assert_no_datagram()
        checks.append('BUSY/refusal never claims link, no retry storm')
    # Auto-announcement lifecycle, independently of the transport.
    radio_out.clear()
    s = RefSession(bank,callsign,radio_out.append,logs.append,hosts,target,False,True,local_module)
    s.link.target, s.link.state = target, 'rw'
    s.link.last_rx, s.link.next_send = 1100, 1200
    s.state_change('rw',target,1100)
    s.tick(1100.1)
    assert s.queued and s.queued[0] is s.status_frames
    s.link.state = 'waiting'
    s.link.backoff, s.link.retry_at = 4, 2000
    s.state_change('waiting',target,1100.2)
    assert s.queued is None and s.status_pending == ('notlinked',None)
    s.tick(1100.3)
    expected, _ = announcement(bank,'notlinked',None,callsign,local_module)
    assert s.queued[0] == expected
    # New ACK invalidates a queued failure prompt; the success prompt is authentic.
    s.link.state = 'rw'
    s.state_change('rw',target,1100.4)
    assert s.queued is None and s.status_pending == ('linked',target)
    checks.append('Authentic status announcements and cancellation of stale prompts')
    for check in checks:
        print('PASS: ' + check)
    print('{} REF network checks passed using local UDP only.'.format(len(checks)))
