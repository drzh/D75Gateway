"""Thread-safe dashboard state, settings and command queue."""

from collections import deque
from pathlib import Path
import json
import hashlib
import logging
import os
import queue
import re
import tempfile
import threading
import time

from d75gateway import __version__
from d75gateway.audio import VOICE_LANGS, migrate_voice
from d75gateway.hosts import ALL_RE
from d75gateway.tasks import TaskBook, TERMINAL
from d75gateway.platform_io import sync_parent, monotonic


UI_LANGS = ('zh_CN', 'en_US')


def web_atomic_json(path, data):
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=str(path.parent),
                prefix='.' + path.name + '.', delete=False) as out:
            temp = out.name
            json.dump(data, out, ensure_ascii=False, indent=2)
            out.write('\n'); out.flush(); os.fsync(out.fileno())
        os.replace(temp, str(path)); temp = None
        sync_parent(path)
    finally:
        if temp:
            try: os.unlink(temp)
            except OSError: pass


class WebControl:
    def __init__(self, hosts, banks, language, path, callsign, log, ui_language='zh_CN', updater=None, history=None, history_error=None):
        self.hosts, self.banks, self.log = hosts, banks, log
        self.updater = updater
        self.history, self.history_error = history, history_error
        self.path = Path(path) if path else None
        self.callsign = callsign
        self.settings_lock = threading.Lock()
        self.lock = threading.Lock()
        self.commands = queue.Queue(maxsize=8)
        self.tasks = TaskBook()
        self.link_task = None
        self.accepting = True
        self.task_lock = threading.RLock()
        self.logs, self.heard = deque(maxlen=120), deque(maxlen=50)
        self.recent = deque(maxlen=20)
        self.snapshot = dict(bluetooth=False, link_state='idle', target=None, desired=None,
                             confirmed=None, protocol=None, tx_allowed=False, activity='idle',
                             state_dirty=False, uptime=0, current_station=None)
        self.started, self.next_snapshot = monotonic(), 0
        self.settings = dict(schema=1, callsign=callsign, ui_language=ui_language,
                             voice_language=language, voice_mode='full', favorites=[])
        self.metrics = None
        self.monitor = None
        self.saved = None
        if self.path:
            try:
                with self.path.open(encoding='utf-8') as f: raw = f.read(65537)
                if len(raw) > 65536: raise ValueError('settings too large')
                loaded = json.loads(raw)
                if isinstance(loaded, dict) and loaded.get('voice_language') == 'zh_CN':
                    loaded['voice_language'] = migrate_voice('zh_CN', self.banks)
                    self.settings = self.validate_settings(loaded)
                    try:
                        web_atomic_json(self.path, self.settings)
                        self.saved = True
                    except OSError:
                        self.saved = False
                else:
                    self.settings = self.validate_settings(loaded); self.saved = True
            except FileNotFoundError:
                pass
            except (OSError, ValueError, TypeError) as exc:
                self.log('Web settings not restored; keeping defaults: ' + str(exc)); self.saved = False

    def validate_settings(self, data):
        if not isinstance(data, dict) or set(data) != set(self.settings):
            raise ValueError('invalid settings fields')
        if data['schema'] != 1 or data['callsign'] != self.callsign:
            raise ValueError('wrong settings version or callsign')
        if data['ui_language'] not in UI_LANGS or data['voice_language'] not in VOICE_LANGS or data['voice_mode'] not in ('full','short','off'):
            raise ValueError('invalid language or voice mode')
        fav = data['favorites']
        if not isinstance(fav, list) or len(fav) > 100:
            raise ValueError('at most 100 favorites')
        seen = set(); clean = []
        for item in fav:
            if not isinstance(item, dict) or not {'target','note'} <= set(item) or set(item)-{'target','note','group'}:
                raise ValueError('invalid favorite')
            target, note = item['target'], item['note']
            if not isinstance(target, str) or not ALL_RE.fullmatch(target) or target in seen:
                raise ValueError('invalid or duplicate favorite target')
            if not isinstance(note, str) or len(note) > 80 or any(ord(c) < 32 for c in note):
                raise ValueError('invalid favorite note')
            group = item.get('group', '')
            if not isinstance(group, str) or len(group)>40 or any(ord(c)<32 for c in group):
                raise ValueError('invalid favorite group')
            seen.add(target); clean.append(dict(target=target,note=note, **({'group':group} if group else {})))
        return dict(data, favorites=clean)

    def dashboard_language(self):
        return self.settings['ui_language']

    def change_settings(self, data):
        if not isinstance(data, dict) or not data or set(data) - {'ui_language','voice_language','voice_mode','favorites','favorites_expected'}:
            raise ValueError('invalid settings update')
        with self.settings_lock:
            data = dict(data)
            if 'favorites_expected' in data:
                if 'favorites' not in data:
                    raise ValueError('favorites_expected requires favorites')
                expected = data.pop('favorites_expected')
                if expected != self.settings['favorites']:
                    raise ValueError('Favorites changed; refresh and try again')
            new = self.validate_settings(dict(self.settings, **data))
            self.settings = new
            if self.path:
                try:
                    web_atomic_json(self.path, new); self.saved = True
                except OSError as exc:
                    self.saved = False
                    self.log('Web settings in RAM only: ' + str(exc))
            else:
                self.saved = None
            return dict(settings=new, saved=self.saved, effective_voice=self.voice()[0])

    def voice(self):
        cfg = self.settings
        lang = cfg['voice_language']
        if not self.banks:
            return None, None, 'off'
        if lang not in self.banks:
            lang = next((name for name in ('en_US', 'en_GB') if name in self.banks),
                        next(iter(self.banks)))
        return lang, self.banks[lang], cfg['voice_mode']

    def record(self, msg):
        # Only bounded, short memory operations in the radio thread.
        stamp = time.time()
        with self.lock:
            self.logs.append(dict(time=stamp, message=str(msg)[:400]))
            m = re.search(r'Network RX start: ([A-Z0-9 /-]{1,8}) via ((?:REF|XRF|DCS|XLX)[0-9]{3}[A-Z])$', str(msg))
            if m:
                self.heard.append(dict(time=stamp, callsign=m.group(1).strip(), target=m.group(2)))

    def publish(self, store, session, now, force=False):
        if not force and now < self.next_snapshot:
            return
        self.next_snapshot = now + .25
        s = session
        info = dict(bluetooth=s is not None, desired=store.desired, confirmed=store.last_confirmed,
                    link_state=s.link.state if s else ('refused' if store.refused else 'idle'),
                    target=s.link.target if s and s.link.linked else None,
                    protocol=getattr(s.link, 'protocol', 'dplus') if s and s.link.target else None,
                    tx_allowed=bool(s and s.enable_tx and s.link.state=='rw'),
                    activity=('tx' if s and s.tx_id is not None else 'rx' if s and s.rx_id is not None else
                              'local' if s and (s.receiving or s.playing or s.queued) else 'idle'),
                    state_dirty=store.dirty, uptime=int(now-self.started),
                    current_station=s.current_station(now) if s and hasattr(s, 'current_station') else None,
                    network_metrics=self.metrics.snapshot(now, len(s.rx_buf) if s else 0) if self.metrics else {})
        with self.lock:
            if info['target'] and info['target'] != self.snapshot.get('target'):
                self.recent = deque((x for x in self.recent if x['target'] != info['target']), maxlen=20)
                self.recent.appendleft(dict(target=info['target'], time=time.time()))
            self.snapshot = info

    def status(self):
        with self.lock:
            data = dict(self.snapshot, logs=list(self.logs), heard=list(reversed(self.heard)), recent_links=list(self.recent))
        names = self.hosts.snapshot() if hasattr(self.hosts, 'snapshot') else self.hosts
        return dict(data, audio=self.audio.status() if hasattr(self, 'audio') else None, callsign=self.callsign, settings=self.settings, settings_saved=self.saved,
                    effective_voice=self.voice()[0], available_voices=sorted(self.banks),
                    pending=self.commands.qsize(), version=__version__, tasks=self.tasks.snapshot(), task_epoch=self.tasks.epoch,
                    system=self.monitor.status() if self.monitor else {},
                    history=self.history.status() if self.history else dict(enabled=False, available=False, error=self.history_error),
                    host_update=self.updater.status() if self.updater else dict(enabled=False),
                    # Detect same-size catalog changes (including custom overrides).
                    host_revision=hashlib.sha256(json.dumps(names, sort_keys=True).encode('utf-8')).hexdigest(),
                    host_count=len(names),
                    host_counts={prefix: sum(n.startswith(prefix) for n in names)
                                 for prefix in ('REF','XRF','DCS','XLX')})

    def enqueue(self, data):
        with self.task_lock:
            return self._enqueue(data)

    def _enqueue(self, data):
        if not self.accepting:
            raise ValueError('Gateway is stopping')
        if not isinstance(data, dict) or data.get('action') not in ('link','unlink','info','preview','hosts_update','hosts_schedule','host_set','host_delete','host_import'):
            raise ValueError('invalid action')
        action = data['action']; target = data.get('target')
        if action in ('host_set','host_delete','host_import'):
            from d75gateway.host_overrides import validate_edit
            validate_edit(data)
            if not self.updater:
                raise ValueError('Host editing requires a running gateway')
            task = self.tasks.create(action, data.get('name'))
            self.tasks.set(task, 'running')
            if not self.updater.request(edit=data, callback=lambda state, detail: self.tasks.set(task, state, detail)):
                self.tasks.set(task, 'failed', 'Another Hosts operation is running')
            return dict(task_id=task, queued=False)
        if action == 'link':
            if set(data) != {'action','target'} or not isinstance(target,str) or not ALL_RE.fullmatch(target) or target[:6] not in self.hosts:
                raise ValueError('unknown or invalid reflector target')
        elif action == 'preview':
            if not self.banks:
                raise ValueError('No voice bank installed; import an authorized AMBE voice pack first')
            if (set(data) != {'action','voice_language','voice_mode'} or
                data['voice_language'] not in VOICE_LANGS or data['voice_mode'] not in ('full','short')):
                raise ValueError('invalid preview language or mode; choose full or short')
            target = (data['voice_language'], data['voice_mode'])
        elif action == 'hosts_schedule':
            if set(data) != {'action','hours'} or not self.updater:
                raise ValueError('Host updates disabled or invalid interval')
            self.updater.configure(data['hours'])
            task = self.tasks.create(action)
            self.tasks.set(task, 'completed', 'Refresh interval updated')
            return dict(task_id=task, queued=False)
        elif set(data) != {'action'}:
            raise ValueError('invalid action fields')
        if action=='hosts_update':
            if not self.updater or not self.updater.allow_download:
                raise ValueError('host updates disabled')
            task = self.tasks.create(action)
            self.tasks.set(task, 'running')
            if not self.updater.request(callback=lambda state, detail: self.tasks.set(task, state, detail)):
                self.tasks.set(task, 'failed', 'Host refresh already running or awaiting application')
                raise ValueError('host refresh already running or awaiting application')
            return dict(task_id=task, queued=False)
        if action in ('info','preview'):
            with self.lock:
                if not self.snapshot['bluetooth']:
                    raise ValueError('radio is disconnected')
        with self.task_lock:
            if not self.accepting:
                raise ValueError('Gateway is stopping')
            task = self.tasks.create(action, target if isinstance(target, str) else None)
            try:
                self.commands.put_nowait((monotonic()+30, action, target, task))
            except queue.Full:
                self.tasks.set(task, 'failed', 'Command queue full')
                raise ValueError('command queue full; retry later')
            return dict(task_id=task, queued=True)

    def overrides(self):
        from d75gateway.host_overrides import read
        if not self.updater:
            raise ValueError('Host editing requires a running gateway')
        return dict(records=read(self.updater.directory))

    def check_link(self, store, session):
        if not self.link_task:
            return
        task, target = self.link_task
        row = self.tasks.get(task)
        if not row or row['state'] in TERMINAL:
            self.link_task = None
            return
        if store.desired != target:
            self.tasks.set(task, 'cancelled', 'Link intent was superseded')
        elif session and session.link.target == target:
            if session.link.linked:
                self.tasks.set(task, 'completed', 'Reflector authenticated (' + session.link.state + ')')
            elif session.link.state == 'refused':
                self.tasks.set(task, 'failed', getattr(session.link, 'last_error', None) or 'Reflector refused the request')
        elif store.refused:
            self.tasks.set(task, 'failed', 'Reflector refused the request')

    def close_tasks(self):
        with self.task_lock:
            self.accepting = False
            while True:
                try:
                    entry = self.commands.get_nowait()
                except queue.Empty:
                    break
                if len(entry) == 4:
                    self.tasks.set(entry[3], 'cancelled', 'Gateway stopped')
            if self.link_task:
                self.tasks.set(self.link_task[0], 'cancelled', 'Gateway stopped')
                self.link_task = None

    def process(self, store, session, now):
        self.tasks.expire()
        self.check_link(store, session)
        # Never switch a network stream mid-QSO or interrupt Echo playback.
        if session and (session.receiving or session.tx_id is not None or session.rx_id is not None or session.playing or session.queued):
            return
        try:
            entry = self.commands.get_nowait()
        except queue.Empty:
            return
        expires, action, target = entry[:3]
        task = entry[3] if len(entry) == 4 else None  # legacy local fixtures
        if now > expires:
            self.tasks.set(task, 'timeout', 'Command expired while busy')
            self.log('Web command expired while busy: '+action); return
        if task and not self.tasks.set(task, 'running', seconds=60 if action == 'link' else None):
            return
        try:
            if action == 'link' and target[:6] not in self.hosts:
                self.tasks.set(task, 'failed', 'Target no longer in Hosts'); return
            if action in ('link','unlink') and self.link_task:
                self.tasks.set(self.link_task[0], 'cancelled', 'Superseded by another link command')
                self.link_task = None
            if action == 'preview':
                if session:
                    session.preview(*target, now=now)
                    session.track_playback(task)
                else:
                    self.tasks.set(task, 'failed', 'Radio disconnected')
                return
            if session:
                command = target+'L' if action=='link' else '       U' if action=='unlink' else '       I'
                session.handle_command(command, [], now)
            elif action in ('link','unlink'):
                store.update(target if action=='link' else None, explicit=True)
            else:
                self.tasks.set(task, 'failed', 'Radio disconnected'); return
            if action == 'link' and task:
                self.link_task = (task, target)
                self.check_link(store, session)
            elif action == 'unlink':
                self.tasks.set(task, 'completed', 'Local link closed and reconnect intent cleared')
            elif action == 'info':
                session.track_playback(task)
            self.log('Web command applied: '+action+(' '+target if target else ''))
        except (OSError, ValueError, RuntimeError) as exc:
            self.tasks.set(task, 'failed', str(exc))
            if isinstance(exc, OSError):
                raise  # preserve radio recovery


class WebLogHandler(logging.Handler):
    def __init__(self, web):
        super().__init__(); self.web = web
    def emit(self, record):
        self.web.record(record.getMessage())
