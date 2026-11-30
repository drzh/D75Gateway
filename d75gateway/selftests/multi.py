"""DExtra/DCS/XLX loopback regression checks (13)."""

from pathlib import Path
import socket
import tempfile

from d75gateway.hosts import load_multi_hosts
from d75gateway.mmdvm import EOT, NULL_SLOW, SILENCE, SYNC, frame, make_header
from d75gateway.protocols.dplus import CONNECT, DISCONNECT, POLL, RESULT_PREFIX, login_packet, tx_end, tx_header, tx_voice
from d75gateway.protocols.legacy import dcs_packet, dextra_packet, legacy_connect, legacy_disconnect, legacy_poll, module_field
from d75gateway.selftests.common import test_header
from d75gateway.sessions.reflector import MultiSession


def multi_self_test(bank, callsign, local_module):
    checks = []
    with tempfile.TemporaryDirectory() as folder:
        Path(folder, 'dplus.txt').write_text('REF030 127.0.0.1\n')
        Path(folder, 'dextra.txt').write_text('XRF757 localhost\nXLX078 example.org\nXLX002 other.example\n')
        Path(folder, 'dcs.txt').write_text('DCS002 192.0.2.1\nXLX002 192.0.2.2\nDCS802 192.0.2.2\n')
        hosts = load_multi_hosts(folder)
        assert hosts['XLX002'] == ('dcs','192.0.2.2',30051)
        assert hosts['DCS002'] == ('dcs','192.0.2.1',30051)
        assert hosts['XLX078'] == ('dextra','example.org',30001)
        assert load_multi_hosts(folder,'dextra')['XLX002'] == ('dextra','other.example',30001)
        assert load_multi_hosts(folder,'dcs')['XLX078'] == ('dcs','example.org',30051)
        assert 'XLX802' not in hosts
    checks.append('Exact host resolution; XLX transport override; no numeric alias guessing')
    local = callsign.ljust(8).encode('ascii')
    lm = local_module.encode('ascii')
    assert legacy_connect(callsign,local_module,'XRF757A','dextra') == local+lm+b'A\x0b'
    req = legacy_connect(callsign,local_module,'DCS002A','dcs')
    assert len(req)==519 and req[:19]==local+lm+b'A\0DCS002  '
    assert legacy_poll(callsign,local_module,'DCS002A','dcs') == (callsign.ljust(7)+local_module).encode()+b'\0DCS002 A'
    assert len(legacy_disconnect(callsign,local_module,'DCS002A','dcs')) == 19
    checks.append('Independent wire layout checks for connect, keepalive and unlink')
    own = test_header(callsign,'CQCQCQ  ')
    h = tx_header(own,'XRF757A',callsign,local_module,0x1234)
    assert len(dextra_packet(h))==56 and dextra_packet(h)[:4]==b'DSVT'
    e = dextra_packet(tx_end(0x1234,4))
    assert len(e)==27 and e[14]==0x44
    body=tx_header(own,'DCS002A',callsign,local_module,0x1234)[17:56]
    p=dcs_packet(body,0x1234,4,SILENCE+NULL_SLOW,0x010203)
    assert len(p)==100 and p[:4]==b'0001' and p[7:15]==b'DCS002 A'
    assert p[43:46]==b'\x34\x12\x04' and p[46:58]==SILENCE+NULL_SLOW
    assert p[58:64]==b'\x03\x02\x01\x01\x00\x21'
    assert dcs_packet(body,0x1234,4,SILENCE+SYNC,0,True)[45]==0x44
    checks.append('DExtra 56/27 byte framing and DCS 100 byte framing including EOT')
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as server:
        server.bind(('127.0.0.1',0));server.settimeout(1)
        port=server.getsockname()[1]
        hosts={name:(proto,'127.0.0.1',port) for name,proto in [('REF030','dplus'),('XRF757','dextra'),('DCS002','dcs'),('XLX002','dcs'),('XLX078','dextra')]}
        out, logs = [], []
        def recv(): return server.recvfrom(2048)
        def empty():
            server.setblocking(False)
            try:
                try: raise AssertionError('Unexpected UDP '+server.recvfrom(2048)[0].hex())
                except BlockingIOError: pass
            finally: server.settimeout(1)
        def legacy_handshake(s, target, now, start=True):
            if start: s.start(now)
            s.tick(now)
            p,peer=recv()
            proto=s.link.protocol
            assert p==legacy_connect(callsign,local_module,s.link.wire,proto)
            # Unrelated module ACK cannot connect.
            wrong=b'B' if target[-1]!='B' else b'A'
            server.sendto(local+lm+wrong+b'ACK\0',peer)
            s.link.receive(now+.01)
            assert s.link.state=='linking'
            server.sendto(local+lm+target[-1:].encode()+b'ACK\0',peer)
            s.link.receive(now+.02)
            assert s.link.state=='rw' and s.link.target==target
            s.tick(now+.03)
            assert recv()[0]==legacy_poll(callsign,local_module,s.link.wire,proto)
            return peer
        def drain(s,now):
            end=now+15
            while (s.queued or s.playing or s.status_pending or s.rx_id is not None) and now<end:
                s.tick(now);now+=.001
            assert not (s.queued or s.playing or s.status_pending or s.rx_id is not None)
        def close(s,now):
            expected=DISCONNECT if s.link.protocol=='dplus' else legacy_disconnect(callsign,local_module,s.link.wire,s.link.protocol)
            s.shutdown(now)
            assert recv()[0]==expected and recv()[0]==expected
            empty()
        def session(target, tx=True, startup=False):
            return MultiSession(bank,callsign,out.append,logs.append,hosts,target,tx,startup,local_module)
        remote='W1AW' if callsign!='W1AW' else 'N0CALL'
        s=session('XRF757A')
        peer=legacy_handshake(s,'XRF757A',100)
        checks.append('Actual DExtra UDP handshake; mismatched ACK rejected')
        hdr=tx_header(test_header(remote,'CQCQCQ  '),'XRF757A',remote,'B',555)
        wrong=tx_header(test_header(remote,'CQCQCQ  '),'XRF757B',remote,'B',556)
        for packet in (wrong,hdr,hdr,tx_voice(555,0,SILENCE+SYNC),tx_voice(555,2,SILENCE+NULL_SLOW),tx_end(555,3)):
            server.sendto(dextra_packet(packet),peer)
        s.link.receive(100.1);drain(s,100.1)
        assert len(out)==5 and out[0][30:38].strip()==remote.encode() and out[-1]==EOT
        empty()
        checks.append('DExtra RX, module filtering, duplicate header and gap fill')
        s.feed(own+frame(0x11,SILENCE+SYNC)+EOT,100.5)
        hh=[recv()[0] for _ in range(5)]
        assert all(x==hh[0] for x in hh) and hh[0][18:26]==b'XRF757 A'
        sid=int.from_bytes(hh[0][12:14],'little')
        assert recv()[0]==dextra_packet(tx_voice(sid,0,SILENCE+SYNC))
        assert recv()[0]==dextra_packet(tx_end(sid,1))
        checks.append('DExtra TX: repeated header, voice, EOT; slow data blocked')
        # Switch straight from XRF to XLX with radio URCALL, not a fake DCS802 alias.
        s.feed(test_header(callsign,'XLX002AL')+EOT,100.6)
        disconnect=legacy_disconnect(callsign,local_module,'XRF757A','dextra')
        assert recv()[0]==disconnect and recv()[0]==disconnect
        peer=legacy_handshake(s,'XLX002A',100.7,False)
        assert s.link.wire=='DCS002A' and s.link.remote=='127.0.0.1'
        checks.append('On-radio XRF to XLX switching and native-name DCS transport')
        out.clear()
        body=tx_header(test_header(remote,'CQCQCQ  '),'DCS002A',remote,'B',700)[17:56]
        bad=tx_header(test_header(remote,'CQCQCQ  '),'DCS002B',remote,'B',700)[17:56]
        for packet in (dcs_packet(body,700,0,SILENCE+SYNC,0),
                       dcs_packet(bad,700,1,b'X'*12,1),
                       dcs_packet(body,700,1,SILENCE+NULL_SLOW,1),
                       dcs_packet(body,700,2,SILENCE+NULL_SLOW,2,True)):
            server.sendto(packet,peer)
        s.link.receive(100.8);drain(s,100.8)
        assert len(out)==4 and out[0][6:14]==b'XLX002 A' and out[2][3:]==SILENCE+NULL_SLOW and out[-1]==EOT
        empty()
        checks.append('DCS/XLX RX: embedded headers and per-datagram module isolation')
        s.feed(own,101.0);empty()  # DCS has no standalone network header
        sid=s.tx_id
        s.feed(frame(0x11,SILENCE+b'GPS')+frame(0x11,SILENCE+b'GPS')+EOT,101.02)
        data=[recv()[0] for _ in range(3)]
        assert all(len(x)==100 and x[7:15]==b'DCS002 A' and x[43:45]==sid.to_bytes(2,'little') for x in data)
        assert [x[45] for x in data]==[0,1,0x42]
        assert [x[58] for x in data]==[0,1,2] and data[1][55:58]==NULL_SLOW
        s.feed(own+EOT,101.1);empty()
        checks.append('DCS/XLX TX: embedded header, monotonic counter, EOT, no empty stream')
        # Server poll with correct module and local identity, then wrong one.
        keep=module_field('DCS002A')+b' '+callsign.ljust(7).encode()+lm+lm+b'\x0a\0  '
        assert len(keep)==22
        server.sendto(keep,peer);s.link.receive(102)
        assert s.link.last_rx==102
        server.sendto(keep[:7]+b'B'+keep[8:],peer);s.link.receive(103)
        assert s.link.last_rx==102
        s.tick(133)
        assert s.link.state=='waiting' and s.link.sock is None
        assert len(recv()[0])==19 and len(recv()[0])==19
        s.feed(test_header(callsign,'       U')+EOT,134)
        s.tick(200)
        assert s.target is None and s.link.target is None and s.link.sock is None
        empty()
        checks.append('DCS keepalive identity, timeout, explicit unlink cancels retry')
        s=session('XLX078A',False)
        peer=legacy_handshake(s,'XLX078A',300)
        assert s.link.wire=='XRF078A'
        s.feed(own+frame(0x11,SILENCE+SYNC)+EOT,300.1);empty()
        out.clear();s.feed(test_header(callsign,'       E')+frame(0x11,SILENCE+SYNC)+EOT,300.2)
        drain(s,300.2);empty()
        assert out==[make_header(callsign,local_module),frame(0x11,SILENCE+SYNC),EOT]
        close(s,300.9)
        checks.append('XLX/DExtra alternative; RX-only and local Echo isolation')
        s=session('DCS002A');peer=legacy_handshake(s,'DCS002A',400)
        s.feed(test_header(callsign,'REF030CL')+EOT,400.1)
        assert len(recv()[0])==19 and len(recv()[0])==19
        s.tick(400.1);p,peer=recv();assert p==CONNECT
        server.sendto(CONNECT,peer);s.link.receive(400.11)
        assert recv()[0]==login_packet(callsign)
        server.sendto(RESULT_PREFIX+b'OKRO',peer);s.link.receive(400.12)
        assert s.link.state=='ro'
        s.tick(400.13);assert recv()[0]==POLL
        s.feed(own+frame(0x11,SILENCE+SYNC)+EOT,400.2);empty()
        close(s,400.3)
        checks.append('DCS to REF switch; unchanged DPlus handshake and OKRO TX gate')
        s=session('DCS002A');s.start(500);s.tick(500);_,peer=recv()
        server.sendto(local+lm+b'A'+b'NAK\0',peer);s.link.receive(500.1)
        assert s.link.state=='refused' and not s.link.linked
        assert len(recv()[0])==19 and len(recv()[0])==19
        s.tick(700);empty()
        checks.append('Legacy NAK refuses link with no retry storm')
    for check in checks: print('PASS: '+check)
    print('{} multi-protocol checks passed using local UDP only.'.format(len(checks)))
