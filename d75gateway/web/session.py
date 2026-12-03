"""Web-configurable local announcements on the gateway session."""

from d75gateway.audio import web_announcement
from d75gateway.hosts import ALL_RE
from d75gateway.sessions.recovery import RecoverySession


class WebSession(RecoverySession):
    def __init__(self, web, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.web = web
        self.playback_task = None

    def say(self, event, reflector, now):
        language, bank, mode = self.web.voice()
        if bank is None or mode == 'off':
            self.log('Local status announcement muted')
            return
        packets, tokens = web_announcement(bank, language, event, reflector, mode,
                                           self.callsign, self.local_module)
        self.log('Local announcement [{}]: {}'.format(language,' '.join(tokens)))
        self.queue(packets, now)
        self.status_frames = packets

    def preview(self, language, mode, now):
        """Audition selected language without changing link or saved settings.

        Speak the actual status, not a simulated successful link.
        """
        if not self.web.banks:
            self.log('Local preview unavailable: no voice bank installed')
            return
        if language not in self.web.banks:
            language, bank, _ = self.web.voice()
        else:
            bank = self.web.banks[language]
        target = self.link.target if self.link.linked else None
        event = 'linked' if target else 'notlinked'
        packets, tokens = web_announcement(bank, language, event, target, mode,
                                           self.callsign, self.local_module)
        self.log('Local preview [{}]: {}'.format(language, ' '.join(tokens)))
        self.queue(packets, now)
        self.status_frames = packets

    def handle_command(self, urcall, recorded, now):
        if self.web.link_task and (urcall == '       U' or (urcall and urcall.endswith('L') and
                ALL_RE.fullmatch(urcall[:-1]) and urcall[:6] in self.link.hosts)):
            self.web.tasks.set(self.web.link_task[0], 'cancelled', 'Superseded by another radio command')
            self.web.link_task = None
        super().handle_command(urcall, recorded, now)

    def track_playback(self, task):
        if task is None:
            return
        if not self.queued:
            self.web.tasks.set(task, 'failed', 'No local announcement available')
            return
        self.playback_task = (task, self.queued[0])

    def stop_audio(self):
        if self.playback_task:
            self.web.tasks.set(self.playback_task[0], 'cancelled', 'Local playback interrupted')
            self.playback_task = None
        super().stop_audio()

    def tick(self, now):
        pending = self.playback_task
        before = self.index if pending and self.playing is pending[1] else -1
        try:
            super().tick(now)
        except OSError as exc:
            if pending:
                self.web.tasks.set(pending[0], 'failed', str(exc))
                self.playback_task = None
            raise
        if pending and self.playback_task is pending:
            task, packets = pending
            if self.playing is not packets and not (self.queued and self.queued[0] is packets):
                complete = before == len(packets)-1 and self.index == len(packets)
                self.web.tasks.set(task, 'completed' if complete else 'cancelled',
                                   'Local playback finished' if complete else 'Local playback interrupted')
                self.playback_task = None

    def shutdown(self, now):
        if self.playback_task:
            self.web.tasks.set(self.playback_task[0], 'cancelled', 'Radio disconnected')
            self.playback_task = None
        super().shutdown(now)
