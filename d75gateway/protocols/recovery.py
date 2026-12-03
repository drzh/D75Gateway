"""Nonblocking DNS and recovery-aware reflector link."""

import socket

from d75gateway.protocols.multi import MultiLink


class RecoveryLink(MultiLink):
    def __init__(self, entries, callsign, log, on_state, on_dv, local_module,
                 resolver):
        super().__init__(entries, callsign, log, on_state, on_dv, local_module)
        self.resolver = resolver
        self.dns_token, self.dns_ip = None, None
        self.dns_deadline = 0.0
        self.last_error = None

    def request(self, target, now):
        self.last_error = None
        return super().request(target, now)

    def fail(self, reason, now, retry=True):
        self.last_error = str(reason)[:300]
        super().fail(reason, now, retry)

    def close(self, notify=True):
        self.dns_token, self.dns_ip = None, None
        super().close(notify)

    def _connect_ip(self, ip, now):
        # Reuse v0.5 handshake unchanged; keep the configured hostname for
        # future retries so DNS is refreshed on each new UDP session.
        configured = self.remote
        self.remote = ip
        self.state, self.retry_at = 'waiting', now
        try:
            super().tick(now, allow_connect=True)
        finally:
            self.remote = configured

    def tick(self, now, allow_connect=True):
        if self.state == 'resolving':
            if self.dns_ip is None:
                if now >= self.dns_deadline:
                    self.fail('DNS timeout for ' + self.remote, now)
                    return
                result = self.resolver.poll(self.dns_token)
                if result is not None:
                    ip, error = result
                    if error is not None:
                        self.fail('DNS {}: {}'.format(self.remote, error), now)
                        return
                    self.dns_ip = ip
            if self.dns_ip is not None and allow_connect:
                ip = self.dns_ip
                self.dns_ip, self.dns_token = None, None
                self._connect_ip(ip, now)
            return
        if self.state == 'waiting' and now >= self.retry_at and allow_connect:
            try:
                socket.inet_pton(socket.AF_INET, self.remote)
            except OSError:
                self.dns_token = self.resolver.submit(self.remote)
                self.dns_deadline = now + 8.0
                self._state('resolving', now)
                self.log('Resolving {} in background'.format(self.remote))
            else:
                self._connect_ip(self.remote, now)
            return
        super().tick(now, allow_connect=False)
