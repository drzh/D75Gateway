"""Managed gateway lifetime shared by the Windows launcher and Web server.

The HTTP listener stays up even when the radio is stopped. The worker owns all
radio/network state and executes the same CLI/runner path as headless operation.
"""
from collections import deque
from pathlib import Path
import logging
import logging.handlers
import os
import queue
import secrets
import shutil
import sqlite3
import threading
import time

from d75gateway import cli, config
from d75gateway.audio import web_banks
from d75gateway.bluetooth_devices import paired_devices
from d75gateway.history import HistoryReader
from d75gateway.hosts import load_multi_hosts
from d75gateway.monitoring import SystemMonitor
from d75gateway.resource_setup import seed_defaults
from d75gateway.web.control import WebControl, UI_LANGS
from d75gateway.ui_preferences import LanguagePreference
from d75gateway.tasks import TaskBook


class LogBuffer(logging.Handler):
    def __init__(self):
        super().__init__()
        self.rows = deque(maxlen=240)

    def emit(self, record):
        self.rows.append(dict(time=record.created, message=record.getMessage()[:800], level=record.levelname))

    def snapshot(self):
        with self.lock:
            return list(self.rows)


class ManagedController:
    """Serialize lifecycle transitions; do not hold lifecycle locks in voice ticks."""
    def __init__(self, data, run=cli.main, radio_transport=None):
        self.data = Path(data)
        self.data.mkdir(parents=True, exist_ok=True)
        self.path = self.data / 'config.local.json'
        self.lock = threading.RLock()
        self.stop_event = threading.Event()
        self.worker = None
        self.phase = 'stopped'
        self.error = None
        self.config_error = None
        self.closing = False
        self.tickets = {}
        self.tasks = TaskBook()
        self.start_task = self.stop_task = None
        self.run = run
        self.radio_transport = radio_transport
        self.cfg = None
        self.active = None
        self.logger = logging.getLogger('d75-managed')
        self.logs = LogBuffer()
        self.root = logging.getLogger()
        self.previous_level = self.root.level
        self.root.setLevel(logging.INFO)
        self.root.addHandler(self.logs)
        # File I/O is delegated to a bounded queue. Never write a log file in
        # the radio event loop. A full queue drops log messages, not voice.
        self.log_queue = queue.Queue(maxsize=1024)
        self.log_handler = None
        self.log_listener = None
        self.file_handler = None
        try:
            self.file_handler = logging.handlers.RotatingFileHandler(str(self.data / 'gateway.log'), maxBytes=1024*1024, backupCount=3, encoding='utf-8')
            self.file_handler.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(message)s'))
            class BoundedHandler(logging.handlers.QueueHandler):
                def enqueue(self, record):
                    try:
                        self.queue.put_nowait(record)
                    except queue.Full:
                        pass
            self.log_handler = BoundedHandler(self.log_queue)
            self.log_listener = logging.handlers.QueueListener(self.log_queue, self.file_handler)
            self.log_listener.start()
            self.root.addHandler(self.log_handler)
        except OSError as exc:
            self.logger.warning('Persistent logging unavailable: %s', exc)
        try:
            self.cfg = config.load(self.path)
        except (OSError, ValueError) as exc:
            self.config_error = str(exc)
            self.logger.warning('Configuration not restored: %s; original file preserved', exc)
        try:
            seed_defaults(self.data)
        except (OSError, ValueError) as exc:
            self.logger.warning('Default resource installation failed: %s', exc)
        self.monitor = SystemMonitor(self.data)
        self.offline = self._offline()
        self.language = LanguagePreference(self.data / 'ui-language.json',
                                           self.offline.settings['ui_language'], self.logger.warning)
        # Migrate only a valid saved legacy Web preference. A new installation
        # needs no write until the user chooses a language.
        if self.language.saved is None and self.offline.saved is True:
            try:
                self.language.change(self.language.language)
            except OSError as exc:
                self.logger.warning('UI preference migration could not be saved: %s', exc)

    def _offline(self):
        try:
            hosts = load_multi_hosts(self.data / 'hosts')
        except (OSError, ValueError):
            hosts = {}
        banks = web_banks(str(self.data / 'audio'), None, None, 'en_US', self.logger.info)
        hist = None
        error = None
        if self.cfg and self.cfg['history_enabled'] and (self.data / 'history.sqlite3').is_file():
            try:
                hist = HistoryReader(self.data / 'history.sqlite3', self.cfg['history_days'])
            except (OSError, ValueError, sqlite3.Error) as exc:
                error = str(exc)[:200]
        control = WebControl(hosts, banks, 'en_US', self.data / 'web.json' if self.cfg else None,
                             self.cfg['callsign'] if self.cfg else '', self.logger.info,
                             ui_language='zh_CN', history=hist, history_error=error)
        control.monitor = self.monitor
        control.tasks = self.tasks
        return control

    @property
    def control(self):
        # Reference assignment is atomic; an HTTP query holds its own object.
        return self.active or self.offline

    @property
    def hosts(self):
        return self.control.hosts

    @property
    def history(self):
        return self.control.history

    def configuration(self):
        with self.lock:
            return dict(config=self.cfg or dict(config.OPTIONS, **config.BASE), configured=self.cfg is not None,
                        config_error=self.config_error, phase=self.phase, error=self.error)

    def save_configuration(self, body):
        cfg = config.validate(body)
        with self.lock:
            if self.closing or self.phase != 'stopped':
                raise ValueError('Stop the gateway before changing station configuration')
            if self.config_error and self.path.exists():
                # Keep a uniquely named copy before a deliberate repair.
                backup = self.path.with_name('config.local.{}.bak'.format(time.time_ns()))
                shutil.copy2(str(self.path), str(backup))
            previous = self.cfg
            # Existing saved link intent is tied to the callsign. Archive it
            # rather than accidentally using an old operator's reflector.
            state = self.data / 'state.json'
            if previous and previous['callsign'] != cfg['callsign'] and state.is_file():
                shutil.copy2(str(state), str(self.data / ('state.json.{}.bak'.format(time.time_ns()))))
            self.cfg = config.save(self.path, cfg)
            self.config_error = None
            self.error = None
            self.offline = self._offline()
            self.logger.info('Station configuration saved; start explicitly to apply')
            return self.configuration()

    def attach(self, web):
        with self.lock:
            web.tasks = self.tasks
            self.active = web
            if not self.stop_event.is_set():
                self.phase = 'running'
                self.tasks.set(self.start_task, 'completed', 'Gateway worker started; radio connection is shown separately')

    def start(self):
        with self.lock:
            if self.closing:
                raise ValueError('Application is exiting')
            if self.phase != 'stopped':
                raise ValueError('Gateway is already starting, running or stopping')
            if not self.cfg:
                raise ValueError('Complete station configuration first')
            self.stop_event.clear()
            self.error = None
            self.start_task = self.tasks.create('start')
            self.tasks.set(self.start_task, 'running')
            self.phase = 'starting'
            argv = config.arguments(self.data, self.cfg)
            self.worker = threading.Thread(target=self._work, args=(argv,), name='gateway-radio')
            self.worker.start()
            return dict(phase=self.phase, task_id=self.start_task)

    def _work(self, argv):
        try:
            self.run(argv, managed=self)
        except SystemExit as exc:
            if exc.code:
                self.error = 'Gateway startup failed (exit {}); see logs'.format(exc.code)
                self.logger.error(self.error)
        except Exception as exc:
            self.error = str(exc)[:500]
            self.logger.exception('Gateway worker failed: %s', exc)
        finally:
            # Keep the listener alive and reload persisted settings/history.
            # The radio worker has released ownership before becoming stopped.
            with self.lock:
                self.active = None
                try:
                    self.offline = self._offline()
                except Exception as exc:
                    self.logger.error('Could not reload offline view: %s', exc)
                self.phase = 'stopped'
                self.tasks.set(self.start_task, 'failed' if self.error else 'cancelled', self.error or 'Worker stopped before startup completed')
                self.tasks.set(self.stop_task, 'completed', 'Gateway worker stopped; management remains available')
            self.logger.info('Gateway worker stopped')

    def stop(self):
        with self.lock:
            if self.phase == 'stopping':
                return dict(phase=self.phase, task_id=self.stop_task)
            self.stop_task = self.tasks.create('stop')
            if self.phase != 'stopped':
                self.phase = 'stopping'
                self.stop_event.set()
                self.tasks.set(self.stop_task, 'running')
            else:
                self.tasks.set(self.stop_task, 'completed', 'Gateway already stopped')
            return dict(phase=self.phase, task_id=self.stop_task)

    def status(self):
        control = self.control
        status = control.status()
        with self.lock:
            status['settings'] = dict(status['settings'], ui_language=self.language.language)
            status['ui_language_saved'] = self.language.saved
            status['managed'] = self.configuration()
            if self.phase == 'stopped':
                status['uptime'] = 0
                status['host_update']['editable'] = not self.closing
        status['logs'] = self.logs.snapshot()[-120:]
        status['tasks'] = self.tasks.snapshot()
        return status

    def dashboard_language(self):
        return self.language.language

    def change_settings(self, data):
        if not isinstance(data, dict) or not data:
            raise ValueError('Invalid settings update')
        with self.lock:
            if self.closing:
                raise ValueError('Application is exiting')
            data = dict(data)
            has_language = 'ui_language' in data
            language = data.pop('ui_language', None)
            if has_language and language not in UI_LANGS:
                raise ValueError('Invalid UI language')
            if data:
                if self.phase in ('starting', 'stopping'):
                    raise ValueError('Wait for the gateway transition to finish')
                if not self.cfg:
                    raise ValueError('Save station configuration first')
                result = self.control.change_settings(data)
            else:
                result = dict(settings=self.control.settings, saved=True,
                              effective_voice=self.control.voice()[0])
            if has_language:
                try:
                    self.language.change(language)
                except OSError as exc:
                    # Other settings in a combined legacy request may already
                    # have been applied. Return the actual language and flag
                    # the failure without implying rollback of those settings.
                    self.logger.warning('UI preference not saved: %s', exc)
                    result['saved'] = False
                    result['ui_language_error'] = 'UI language could not be saved'
            result['settings'] = dict(result['settings'], ui_language=self.language.language)
            result['ui_language_saved'] = self.language.saved
            return result

    def enqueue(self, data):
        with self.lock:
            if not self.closing and self.phase == 'stopped' and isinstance(data, dict) and data.get('action') in ('host_set','host_delete','host_import'):
                from d75gateway.host_overrides import validate_edit, edit
                validate_edit(data)
                task = self.tasks.create(data['action'], data.get('name'))
                self.tasks.set(task, 'running')
                try:
                    edit(self.data / 'hosts', data)
                    self.offline = self._offline()
                    self.tasks.set(task, 'completed', 'Host override saved and catalog reloaded')
                except (OSError, ValueError, TypeError) as exc:
                    self.tasks.set(task, 'failed', str(exc))
                return dict(task_id=task, queued=False)
            if self.closing or self.phase != 'running' or self.active is None:
                raise ValueError('Start the gateway before issuing radio or Hosts commands')
            return self.active.enqueue(data)

    def lifecycle(self, data):
        if not isinstance(data, dict) or set(data) != {'action'}:
            raise ValueError('Invalid lifecycle command')
        if data['action'] == 'start':
            return self.start()
        if data['action'] == 'stop':
            return self.stop()
        raise ValueError('Invalid lifecycle command')

    def overrides(self):
        from d75gateway.host_overrides import read
        return dict(records=read(self.data / "hosts"))

    def devices(self):
        return dict(devices=self.radio_transport.devices() if self.radio_transport is not None else paired_devices())

    def issue_ticket(self):
        """Short-lived, single-use credential for the local launcher browser."""
        with self.lock:
            if self.closing:
                raise ValueError('Application is exiting')
            now = time.monotonic()
            self.tickets = {k:v for k,v in self.tickets.items() if v > now}
            if len(self.tickets) >= 8:
                self.tickets.pop(next(iter(self.tickets)))
            ticket = secrets.token_urlsafe(32)
            self.tickets[ticket] = now + 60
            return ticket

    def consume_ticket(self, value):
        if not isinstance(value, str) or len(value) > 128:
            return False
        with self.lock:
            expiry = self.tickets.pop(value, 0)
            return not self.closing and expiry > time.monotonic()

    def close(self):
        with self.lock:
            self.closing = True
        self.stop()
        worker = self.worker
        if worker and worker is not threading.current_thread():
            worker.join()
        self.monitor.close()
        self.root.removeHandler(self.logs)
        if self.log_handler:
            self.root.removeHandler(self.log_handler)
            # QueueListener's default sentinel insertion is nonblocking. Give
            # it room after the last producer has been detached.
            if self.log_queue.full():
                try: self.log_queue.get_nowait()
                except queue.Empty: pass
            self.log_listener.stop()
            self.file_handler.close()
            self.log_handler.close()
        self.logs.close()
        self.root.setLevel(self.previous_level)
