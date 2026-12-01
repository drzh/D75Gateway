"""Radio-thread counters, published as small immutable snapshots.

Sequence numbers wrap every 21 frames; only the same small gaps that the
playout code conceals are counted. Large jumps are ambiguous, not proof of
network packet loss. No artificial pings or timing changes.
"""

class NetworkMetrics:
    def __init__(self):
        self.received = self.accepted = self.sent = self.played = self.missing = 0
        self.duplicates = self.rejected = self.overruns = self.underruns = 0
        self.peak = self.connections = self.links = 0
        self.last_seq = self.last_arrival = self.last_played = None
        self.jitter = self.interval = None
        self.interval_count = 0
        self.starving = False
        self.radio_since = self.link_since = None

    def radio(self, now):
        self.connections += 1
        self.radio_since = now

    def disconnected(self):
        self.radio_since = self.link_since = None
        self.reset_stream()

    def link(self, state, now):
        if state in ('rw', 'ro'):
            if self.link_since is None:
                self.links += 1
                self.link_since = now
        else:
            self.link_since = None

    def reset_stream(self):
        self.last_seq = self.last_arrival = self.last_played = None
        self.starving = False

    def voice_received(self, seq, gap, now):
        self.received += 1
        if gap > 3:
            if seq == self.last_seq:
                self.duplicates += 1
            else:
                self.rejected += 1
            return
        self.accepted += 1
        self.missing += gap
        if self.last_arrival is not None:
            delta = abs((now - self.last_arrival) - (gap + 1) * .02) * 1000
            self.jitter = delta if self.jitter is None else self.jitter + (delta - self.jitter) / 16
        self.last_seq, self.last_arrival = seq, now

    def buffered(self, depth):
        self.peak = max(self.peak, depth)

    def played_frame(self, now):
        self.played += 1
        if self.last_played is not None:
            sample = (now - self.last_played) * 1000
            self.interval_count += 1
            self.interval = sample if self.interval is None else self.interval + (sample - self.interval) / self.interval_count
        self.last_played = now
        self.starving = False

    def underrun(self):
        if not self.starving:
            self.underruns += 1
        self.starving = True
        self.last_played = None

    def snapshot(self, now, depth=0):
        denom = self.accepted + self.missing
        return dict(rx_frames=self.received, accepted_frames=self.accepted, tx_frames=self.sent,
                    played_frames=self.played, missing_frames=self.missing,
                    duplicate_candidates=self.duplicates, ambiguous_sequence_frames=self.rejected,
                    estimated_loss_pct=round(100 * self.missing / denom, 3) if denom else None,
                    jitter_ms=round(self.jitter, 3) if self.jitter is not None else None,
                    frame_interval_ms=round(self.interval, 3) if self.interval is not None else None,
                    keepalive_rtt_ms=None, buffer_depth=depth, peak_buffer_depth=self.peak,
                    overruns=self.overruns, underruns=self.underruns,
                    bluetooth_reconnects=max(0, self.connections - 1),
                    reflector_relinks=max(0, self.links - 1),
                    bluetooth_uptime=int(now - self.radio_since) if self.radio_since is not None else None,
                    reflector_uptime=int(now - self.link_since) if self.link_since is not None else None)
