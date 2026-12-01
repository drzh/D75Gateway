"""Thread-safe dashboard state, settings and command queue."""

from collections import deque
from pathlib import Path
import json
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
        self.logs, self.heard = deque(maxlen=120), deque(maxlen=50)
        self.snapshot = dict(bluetooth=False, link_state='idle', target=None, desired=None,
                             confirmed=None, protocol=None, tx_allowed=False, activity='idle',
                             state_dirty=False, uptime=0)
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
            if not isinstance(item, dict) or set(item) != {'target','note'}:
                raise ValueError('invalid favorite')
            target, note = item['target'], item['note']
            if not isinstance(target, str) or not ALL_RE.fullmatch(target) or target in seen:
                raise ValueError('invalid or duplicate favorite target')
            if not isinstance(note, str) or len(note) > 80 or any(ord(c) < 32 for c in note):
                raise ValueError('invalid favorite note')
            seen.add(target); clean.append(dict(target=target,note=note))
        return dict(data, favorites=clean)

    def change_settings(self, data):
        if not isinstance(data, dict) or not data or set(data) - {'ui_language','voice_language','voice_mode','favorites'}:
            raise ValueError('invalid settings update')
        with self.settings_lock:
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
                    protocol=s.link.protocol if s and s.link.target else None,
                    tx_allowed=bool(s and s.enable_tx and s.link.state=='rw'),
                    activity=('tx' if s and s.tx_id is not None else 'rx' if s and s.rx_id is not None else
                              'local' if s and (s.receiving or s.playing or s.queued) else 'idle'),
                    state_dirty=store.dirty, uptime=int(now-self.started),
                    network_metrics=self.metrics.snapshot(now, len(s.rx_buf) if s else 0) if self.metrics else {})
        with self.lock:
            self.snapshot = info

    def status(self):
        with self.lock:
            data = dict(self.snapshot, logs=list(self.logs), heard=list(reversed(self.heard)))
        names = self.hosts.snapshot() if hasattr(self.hosts, 'snapshot') else self.hosts
        return dict(data, callsign=self.callsign, settings=self.settings, settings_saved=self.saved,
                    effective_voice=self.voice()[0], available_voices=sorted(self.banks),
                    pending=self.commands.qsize(), version=__version__,
                    system=self.monitor.status() if self.monitor else {},
                    history=self.history.status() if self.history else dict(enabled=False, available=False, error=self.history_error),
                    host_update=self.updater.status() if self.updater else dict(enabled=False),
                    host_count=len(names),
                    host_counts={prefix: sum(n.startswith(prefix) for n in names)
                                 for prefix in ('REF','XRF','DCS','XLX')})

    def enqueue(self, data):
        if not isinstance(data, dict) or data.get('action') not in ('link','unlink','info','preview','hosts_update','hosts_schedule'):
            raise ValueError('invalid action')
        action = data['action']; target = data.get('target')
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
            return
        elif set(data) != {'action'}:
            raise ValueError('invalid action fields')
        if action=='hosts_update':
            if not self.updater:
                raise ValueError('host updates disabled')
            if not self.updater.request():
                raise ValueError('host refresh already running or awaiting application')
            return
        if action in ('info','preview'):
            with self.lock:
                if not self.snapshot['bluetooth']:
                    raise ValueError('radio is disconnected')
        try: self.commands.put_nowait((monotonic()+30,action,target))
        except queue.Full: raise ValueError('command queue full; retry later')

    def process(self, store, session, now):
        # Never switch a network stream mid-QSO or interrupt Echo playback.
        if session and (session.receiving or session.tx_id is not None or session.rx_id is not None or session.playing or session.queued):
            return
        try: expires, action, target = self.commands.get_nowait()
        except queue.Empty: return
        if now > expires:
            self.log('Web command expired while busy: '+action); return
        if action == 'link' and target[:6] not in self.hosts:
            self.log('Web link canceled: target no longer in Hosts'); return
        if action == 'preview':
            if session:
                session.preview(*target, now=now)
                self.log('Web local voice preview applied')
            else:
                self.log('Web voice preview canceled: radio disconnected')
            return
        if session:
            command = target+'L' if action=='link' else '       U' if action=='unlink' else '       I'
            session.handle_command(command, [], now)
        elif action in ('link','unlink'):
            store.update(target if action=='link' else None, explicit=True)
        else:
            self.log('Web Info canceled: radio disconnected'); return
        self.log('Web command applied: '+action+(' '+target if target else ''))


class WebLogHandler(logging.Handler):
    def __init__(self, web):
        super().__init__(); self.web = web
    def emit(self, record):
        self.web.record(record.getMessage())
