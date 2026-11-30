"""Resilience regression checks (13)."""

from pathlib import Path
import json
import os
import socket
import tempfile
import threading
import time

from d75gateway.mmdvm import EOT, SILENCE, SYNC, frame, make_header
from d75gateway.protocols.dplus import CONNECT, DISCONNECT, POLL, RESULT_PREFIX, login_packet
from d75gateway.protocols.legacy import legacy_connect, legacy_poll
from d75gateway.resolver import AsyncIPv4Resolver
from d75gateway.selftests.common import test_header
from d75gateway.sessions.recovery import RecoverySession
from d75gateway.state import LinkStateStore


def recovery_self_test(bank, callsign, local_module):
    from unittest import mock
    checks = []
    logs, out = [], []
    with tempfile.TemporaryDirectory() as folder, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
        server.bind(('127.0.0.1', 0))
        server.settimeout(1)
        port = server.getsockname()[1]
        hosts = {name: (proto, ip, port) for name, proto, ip in (
            ('REF030', 'dplus', '127.0.0.1'), ('XRF757', 'dextra', '127.0.0.1'),
            ('XLX002', 'dcs', '127.0.0.1'), ('REF001', 'dplus', 'test-ref.invalid'))}
        path = Path(folder, 'state.json')
        def store(path=path, fallback='REF030C', force=False):
            return LinkStateStore(path, callsign, local_module, fallback, hosts, logs.append, force)
        class FakeResolver:
            def __init__(self): self.jobs, self.answers = [], {}
            def submit(self, host):
                token = object()
                self.jobs.append((token, host))
                return token
            def poll(self, token): return self.answers.pop(token, None)
        resolver = FakeResolver()
        def session(st, resolver=resolver, startup=True):
            return RecoverySession(bank, callsign, out.append, logs.append, hosts,
                                   st, resolver, False, startup, local_module)
        def command(s, cmd, now): s.feed(test_header(callsign, cmd) + EOT, now)
        def empty():
            server.setblocking(False)
            try:
                try: raise AssertionError('Unexpected UDP ' + server.recvfrom(2048)[0].hex())
                except BlockingIOError: pass
            finally: server.settimeout(1)
        def recv(): return server.recvfrom(2048)
        def drain(s, start):
            now = start
            while (s.queued or s.playing or s.status_pending or s.rx_id is not None) and now < start + 20:
                s.tick(now)
                now += .001
            assert not (s.queued or s.playing or s.status_pending or s.rx_id is not None)
        st = store()
        assert st.desired == 'REF030C' and st.dirty and st.flush(1)
        if os.name != 'nt':
            assert path.stat().st_mode & 0o777 == 0o600
        assert store(fallback='XRF757A').desired == 'REF030C'
        checks.append('Missing state uses CLI default; atomic private JSON restored over different CLI default')
        st.update('XLX002A', confirmed='XLX002A')
        assert st.flush(2)
        st.update('XRF757A')
        before = path.read_bytes()
        with mock.patch.object(os, 'replace', side_effect=OSError('simulated read-only filesystem')):
            assert not st.flush(3) and st.dirty
        assert path.read_bytes() == before and list(Path(folder).iterdir()) == [path]
        assert not st.flush(4) and st.dirty  # deferred, not persisted
        assert st.flush(33) and not st.dirty and store().last_confirmed == 'XLX002A'
        checks.append('Failed atomic replace preserves prior state; no orphan temp; retries after 30s')
        st.update(None, explicit=True)
        assert st.flush(34) and store().desired is None and store().last_confirmed == 'XLX002A'
        assert store(force=True).desired == 'REF030C'
        checks.append('Persisted explicit unlink overrides startup default; force option restores CLI target')
        path.write_text('{bad JSON')
        st = store()
        assert st.desired is None and not st.dirty and st.flush(1) and path.read_text() == '{bad JSON'
        s = session(st, startup=False); s.start(1); s.tick(1); empty()
        command(s, 'XLX002AL', 2)
        s.flush_when_idle(2)
        assert store().desired == 'XLX002A'
        s.shutdown(2); empty()
        path.write_text(json.dumps(dict(schema=1, callsign='INVALID', local_module=local_module,
                                        desired='REF030C', last_confirmed=None, refused=False)))
        assert store().desired is None
        checks.append('Corrupt/foreign state fails closed; explicit valid request repairs file')
        missing = Path(folder, 'not-yet', 'state.json')
        st = store(missing)
        assert not st.flush(10) and st.desired == 'REF030C' and st.dirty
        missing.parent.mkdir()
        assert st.flush(40) and store(missing).desired == 'REF030C'
        checks.append('Missing or unwritable state directory does not stop gateway; recovery saves RAM intent')
        # ACK updates last confirmed only after network confirmation. Actual local UDP.
        st = store(force=True); s = session(st)
        s.start(100); s.flush_when_idle(100); s.tick(100)
        p, peer = recv(); assert p == CONNECT
        assert store().last_confirmed is None
        server.sendto(CONNECT, peer); s.link.receive(100.01)
        assert recv()[0] == login_packet(callsign)
        server.sendto(RESULT_PREFIX + b'OKRW', peer); s.link.receive(100.02)
        s.flush_when_idle(100.02); assert store().last_confirmed == 'REF030C'
        s.tick(100.03); assert recv()[0] == POLL
        assert s.queued or s.playing or s.status_pending
        command(s, 'XLX002AL', 100.1)
        s.flush_when_idle(100.1)
        assert recv()[0] == DISCONNECT and recv()[0] == DISCONNECT
        assert store().desired == 'XLX002A' and store().last_confirmed == 'REF030C'
        s.tick(100.2); p, peer = recv(); assert len(p) == 519
        local = callsign.ljust(8).encode('ascii') + local_module.encode('ascii')
        server.sendto(local + b'A' + b'ACK\0', peer); s.link.receive(100.21)
        s.flush_when_idle(100.21); assert store().last_confirmed == 'XLX002A'
        s.tick(100.22); assert recv()[0] == legacy_poll(callsign, local_module, 'DCS002A', 'dcs')
        s.shutdown(100.3); assert len(recv()[0]) == 19 and len(recv()[0]) == 19; empty()
        checks.append('REF and XLX actual loopback ACKs update last confirmed; switch saves desired before ACK')
        # A new radio session remembers intent, and an explicit NAK remains held
        # across both radio reconnections and process restarts.
        st = store(); s = session(st, startup=False)
        s.start(200); s.tick(200); p, peer = recv(); assert len(p) == 519
        server.sendto(local + b'A' + b'NAK\0', peer); s.link.receive(200.1)
        s.flush_when_idle(200.1); assert store().refused and s.link.state == 'refused'
        assert len(recv()[0]) == 19 and len(recv()[0]) == 19
        s.shutdown(201); empty()
        st = store(); s = session(st, startup=False); s.start(300); s.tick(400); empty()
        assert s.link.state == 'refused'
        command(s, 'XLX002AL', 401); s.flush_when_idle(401)
        assert not store().refused
        s.tick(401); p, peer = recv(); assert len(p) == 519
        command(s, '       U', 402); s.flush_when_idle(402)
        assert len(recv()[0]) == 19 and len(recv()[0]) == 19
        s.tick(900); empty(); assert store().desired is None
        checks.append('NAK held across radio/process restart; manual relink clears hold; unlink cancels retry')
        # No file mode preserves intent in memory across radio sessions.
        st = store(None); s = session(st, startup=False)
        s.start(1); command(s, 'XRF757AL', 2); s.shutdown(2)
        s = session(st, startup=False); s.start(3)
        assert s.target == 'XRF757A' and s.link.target == 'XRF757A'
        command(s, '       U', 4); s.shutdown(4); empty()
        assert session(st).target is None
        checks.append('Opt-out mode preserves intent through Bluetooth reconnect in RAM only')
        # Delayed DNS never creates a socket until a valid answer and radio idle.
        st = store(None, 'REF001C'); s = session(st, startup=False)
        s.start(1000); s.tick(1000)
        assert s.link.state == 'resolving' and s.link.sock is None
        token = resolver.jobs[-1][0]
        out.clear(); s.feed(test_header(callsign, '       E') + frame(0x11, SILENCE+SYNC) + EOT, 1000.1)
        drain(s, 1000.1)
        assert out == [make_header(callsign, local_module), frame(0x11, SILENCE+SYNC), EOT]
        empty()
        resolver.answers[token] = ('127.0.0.1', None)
        s.feed(test_header(callsign, 'CQCQCQ  '), 1001)
        s.tick(1001); empty(); assert s.link.sock is None and s.link.dns_ip == '127.0.0.1'
        s.feed(EOT, 1001.1); s.tick(1001.1)
        p, peer = recv(); assert p == CONNECT and s.link.remote == 'test-ref.invalid'
        s.shutdown(1002); assert recv()[0] == DISCONNECT and recv()[0] == DISCONNECT
        checks.append('Background DNS permits Echo/PTT; connection deferred until radio idle; hostname retained')
        # Stale DNS results cannot reopen an unlinked or switched target.
        st = store(None, 'REF001C'); s = session(st, startup=False)
        s.start(1100); s.tick(1100); old = resolver.jobs[-1][0]
        command(s, '       U', 1101); resolver.answers[old] = ('127.0.0.1', None)
        s.tick(1200); empty(); assert s.link.sock is None
        command(s, 'REF001CL', 1201); s.tick(1201); new = resolver.jobs[-1][0]
        assert new is not old
        command(s, 'XRF757AL', 1202); resolver.answers[new] = ('127.0.0.1', None)
        s.tick(1202); p, peer = recv(); assert p == legacy_connect(callsign, local_module, 'XRF757A', 'dextra')
        s.shutdown(1203); assert len(recv()[0]) == 11 and len(recv()[0]) == 11; empty()
        checks.append('Old DNS result cannot reopen an explicitly unlinked or replaced target')
        st = store(None, 'REF001C'); s = session(st, startup=False)
        s.start(1300); s.tick(1300); token = resolver.jobs[-1][0]
        s.tick(1308); assert s.link.state == 'waiting' and s.link.retry_at == 1310
        assert s.last_report == 'notlinked'
        s.tick(1308.1); assert s.queued or s.playing
        # Advance local announcement past playback before the next connection.
        drain(s, 1308.1)
        s.tick(1312); assert s.link.state == 'resolving'
        token2 = resolver.jobs[-1][0]
        assert token2 is not token
        resolver.answers[token2] = (None, 'DNS temporarily unavailable')
        s.tick(1312.1); assert s.link.state == 'waiting' and s.link.backoff == 8
        assert not s.status_pending and not s.queued and not s.playing
        s.tick(1316.1); token3 = resolver.jobs[-1][0]
        resolver.answers[token3] = ('127.0.0.1', None)
        s.tick(1316.2); p, peer = recv(); assert p == CONNECT
        server.sendto(CONNECT, peer); s.link.receive(1316.3); assert recv()[0] == login_packet(callsign)
        server.sendto(RESULT_PREFIX+b'OKRW', peer); s.link.receive(1316.4)
        assert s.link.linked and s.link.backoff == 2
        s.tick(1316.5); assert recv()[0] == POLL
        s.shutdown(1317); assert recv()[0] == DISCONNECT and recv()[0] == DISCONNECT; empty()
        checks.append('DNS timeout and error backoff; only one loss announcement; automatic recovery resets backoff')
        # Actual daemon worker: replace pending requests and return latest answer,
        # even while an obsolete lookup is blocked.
        entered, release = threading.Event(), threading.Event()
        seen = []
        def lookup(host):
            seen.append(host)
            if host == 'first':
                entered.set()
                if not release.wait(2): raise OSError('test timeout')
            return '127.0.0.1'
        worker = AsyncIPv4Resolver(lookup)
        old = worker.submit('first')
        assert entered.wait(1)
        worker.submit('discarded')
        latest = worker.submit('latest')
        assert worker.poll(latest) is None
        release.set()
        deadline = time.monotonic() + 2
        result = None
        while result is None and time.monotonic() < deadline:
            result = worker.poll(latest)
            if result is None: time.sleep(.005)
        assert result == ('127.0.0.1', None) and seen == ['first', 'latest']
        assert worker.poll(old) is None
        checks.append('Actual DNS worker bounds pending jobs and discards obsolete answers')
        # A keepalive loss after ACK must cancel an in-flight success message.
        st = store(None, 'REF030C'); s = session(st)
        s.start(1500); s.tick(1500); _, peer = recv()
        server.sendto(CONNECT, peer); s.link.receive(1500.1); recv()
        server.sendto(RESULT_PREFIX+b'OKRW', peer); s.link.receive(1500.2)
        s.tick(1500.21); recv(); s.tick(1500.5)
        assert s.playing is not None
        out.clear(); s.tick(1531)
        assert s.link.state == 'waiting' and s.tx_id is None and s.rx_id is None
        assert out and out[0] == EOT and (s.status_pending or s.queued)
        assert recv()[0] == DISCONNECT and recv()[0] == DISCONNECT
        s.shutdown(1532); empty()
        checks.append('Keepalive expiry stops stale success playback and clears network streams')
    for check in checks:
        print('PASS: ' + check)
    print('{} resilience checks passed using local UDP and simulated DNS only.'.format(len(checks)))
