"""Persistent connection intent and recovery-aware radio session."""

import re

from d75gateway.protocols.recovery import RecoveryLink
from d75gateway.sessions.reflector import MultiSession


class RecoverySession(MultiSession):
    def __init__(self, bank, callsign, send, log, hosts, store, resolver,
                 enable_tx=False, startup=True, local_module='C', max_echo_seconds=30):
        super().__init__(bank, callsign, send, log, hosts, store.desired,
                         enable_tx, startup, local_module, max_echo_seconds)
        self.store = store
        self.link = RecoveryLink(hosts, callsign, log, self.state_change,
                                 self.network_dv, local_module, resolver)

    def start(self, now):
        if self.store.refused and self.target:
            self.link.target = self.target
            self.link.protocol, self.link.remote, self.link.port = self.link.hosts[self.target[:6]]
            self.link.state = 'refused'
            self.log('Restored refused link {}; send an explicit link command to retry'.format(self.target))
            if self.startup:
                self.say('notlinked', None, now+.5)
            return
        super().start(now)

    def state_change(self, state, target, now):
        # History and intent precede any EOT send that could fail on Bluetooth loss.
        if self.history:
            self.history.link_state(state, target, self.link.protocol)
        if state in ('rw', 'ro'):
            self.store.update(target, confirmed=target)
        elif state == 'refused':
            self.store.update(target, refused=True)
        elif state == 'idle':
            self.store.update(None)
        elif state == 'waiting':
            self.store.update(target)
        # v0.5 cleared a queued or playing Not linked on every failed retry.
        # Keep that response for the same outage; still invalidate stale Linked
        # on loss, and Not linked on actual recovery or explicit target changes.
        same_outage = (state == 'waiting' and self.last_report == 'notlinked'
                       and self.link.backoff > 2.0)
        if same_outage:
            if self.history:
                self.history.end('TX', now, 'link_lost')
            self.tx_id = None
            self.live_tx = None
            self.end_network_rx(now, 'link_lost')
        else:
            super().state_change(state, target, now)

    def handle_command(self, urcall, recorded, now):
        super().handle_command(urcall, recorded, now)
        # Explicit requests also repair a corrupt/unwritable state file when
        # the filesystem becomes writable. Unknown targets do not alter intent.
        if urcall == '       U':
            self.store.update(None, explicit=True)
        elif (urcall and re.fullmatch(r'(REF|XRF|DCS|XLX)[0-9]{3}[A-Z]L', urcall)
              and urcall[:6] in self.link.hosts):
            self.store.update(urcall[:7], explicit=True)

    def flush_when_idle(self, now):
        # No filesystem fsync while handling a PTT or streaming audio.
        if not self.receiving and self.tx_id is None and self.rx_id is None and self.playing is None:
            self.store.flush(now)
