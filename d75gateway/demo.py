"""Isolated, socket-free radio and reflector simulation for Dashboard automation."""
import argparse
from collections import deque
from pathlib import Path
import re
import queue
import secrets
import threading
import time

from d75gateway import config
from d75gateway.audio import VoiceBank
from d75gateway.hosts import ALL_RE
from d75gateway.mmdvm import EOT, NULL_SLOW, SILENCE, SYNC, frame, make_header
from d75gateway.network_metrics import NetworkMetrics
from d75gateway.platform_io import monotonic
from d75gateway.protocols.legacy import module_field, wire_target
from d75gateway.state import LinkStateStore
from d75gateway.tasks import TaskBook
from d75gateway.web.control import WebControl
from d75gateway.web.server import serve_web, load_web_token
from d75gateway.web.session import WebSession

HOSTS = {'REF030': 'dplus', 'REF001': 'dplus', 'XRF001': 'dextra',
         'DCS002': 'dcs', 'DCS802': 'dcs', 'XLX002': 'dcs'}
SCENARIOS = {
    'introduction': [(0, 'link'), (2, 'rx_start')],
    'first-setup': [(0, 'bluetooth_off')],
    'bluetooth': [(0, 'bluetooth_off'), (2, 'bluetooth_on')],
    'reflector-link': [(0, 'link')],
    'echo-test': [(0, 'echo')],
    'qso': [(0, 'rx_start'), (9, 'tx_start'), (18, 'rx_start', 'N0XYZ')],
    'hosts-update': [(0, 'hosts_update')],
    'tasks': [(0, 'rx_start'), (1, 'info'), (3, 'cancel')],
    'network-jitter': [(0, 'rx_start'), (1, 'jitter')],
    'buffer-overrun': [(0, 'rx_start'), (2, 'overrun')],
    'reconnect': [(0, 'link'), (2, 'loss'), (5, 'recover')],
}


class DemoQueue(queue.Queue):
    """Use the same bounded command path, with virtual deadlines."""
    def __init__(self, demo):
        super().__init__(maxsize=8)
        self.demo = demo

    def put_nowait(self, entry):
        super().put_nowait((self.demo.now+30,) + entry[1:])

    def cancel(self, key):
        # All demo queue access is serialized by the demo guard.
        entries = [self.get_nowait() for _ in range(self.qsize())]
        if key is None and entries:
            key = entries[-1][-1]
        for item in entries:
            if item[-1] != key:
                self.put(item)
        if len(entries) == self.qsize():
            raise ValueError('No queued task')
        self.demo.tasks.set(key, 'cancelled', 'Cancelled in demo')


class VirtualRadioTransport:
    def __init__(self):
        self.connected = True
        self.frames = 0

    def sendall(self, packet):
        if not self.connected:
            raise ConnectionError('Virtual radio disconnected')
        self.frames += 1


class VirtualReflectorTransport:
    """No socket methods or live fallback. ACK only after a simulated delay."""
    sock = target = None
    protocol = 'dplus'
    state = 'idle'
    backoff = 2
    online = True
    frames = 0

    def __init__(self, session, hosts):
        self.hosts, self.session = hosts, session

    @property
    def linked(self):
        return self.state == 'rw'

    @property
    def wire(self):
        return wire_target(self.target, self.protocol)

    def transition(self, state, now):
        self.state = state
        self.session.state_change(state, self.target, now)

    def request(self, target, now):
        self.target, self.protocol = target, self.hosts[target[:6]][0]
        self.ack = now + .4
        self.transition('waiting', now)
        return True

    def tick(self, now, allow_connect=True):
        if self.online and allow_connect and self.state == 'waiting' and now >= self.ack:
            self.transition('rw', now)

    def unlink(self, now):
        self.target = None
        self.transition('idle', now)

    def send(self, packet, now):
        if self.linked:
            self.frames += 1
        return self.linked


class Demo(WebControl):
    demo = True

    def __init__(self, manual=False, language='zh_CN'):
        root = Path(__file__).parent / 'resources/defaults/audio'
        banks = {p.stem: VoiceBank(root, p.stem) for p in root.glob('*.ambe')}
        super().__init__({}, banks, 'en_US', None, 'N0DEMO', self.record, language)
        self.guard = threading.RLock()
        self.manual = manual
        self.ticket = secrets.token_urlsafe(32)
        self.ticket_until = monotonic() + 90
        from d75gateway.rx_audio import Monitor, TestTone
        self.audio = Monitor(TestTone)
        self.reset()

    def consume_ticket(self, ticket):
        with self.guard:
            if (self.ticket and monotonic() < self.ticket_until and isinstance(ticket, str)
                    and secrets.compare_digest(ticket.encode(), self.ticket.encode())):
                self.ticket = None
                return True
            return False

    def reset(self):
        if hasattr(self, 'audio'):
            self.audio.configure({'enabled': False})
        self.commands = DemoQueue(self)
        self.stepping = False
        self.accepting = True
        self.tasks, self.link_task = TaskBook(clock=lambda: self.now), None
        self.logs.clear()
        self.heard.clear()
        self.recent.clear()
        self.settings = dict(self.settings, favorites=[], voice_language='en_US', voice_mode='full')
        self.hosts = {k: (v, 'demo.invalid', 0) for k, v in HOSTS.items()}
        self.cfg = None
        self.clock = 0
        self.started = 1000000.0  # fixed origin for deterministic playout
        self.last = monotonic()
        self.events = deque(maxlen=100)
        self.plan, self.stream, self.update = deque(), None, None
        self.running, self.scenario = True, None
        self.radio = VirtualRadioTransport()
        self.store = LinkStateStore(None, self.callsign, 'C', None, self.hosts, self.record)
        self.metrics = NetworkMetrics()
        self.connect()
        self.publish_now()

    @property
    def now(self):
        return self.started + self.clock / 1000

    def connect(self):
        self.radio.connected = True
        self.metrics.radio(self.now)
        s = self.session = WebSession(self, self.banks['en_US'], self.callsign,
                                      self.radio.sendall, self.record, self.hosts,
                                      self.store, None, enable_tx=True, startup=False)
        s.link = VirtualReflectorTransport(s, self.hosts)
        s.enable_tx = self.cfg['enable_tx'] if self.cfg else True
        s.metrics = self.metrics
        s.start(self.now)

    def publish_now(self):
        self.publish(self.store, self.session if self.radio.connected else None, self.now, True)

    def configuration(self):
        return dict(config=self.cfg or dict(config.OPTIONS, **config.BASE),
                    configured=self.cfg is not None,
                    phase='running' if self.radio.connected else 'stopped')

    def overrides(self):
        return dict(records={})

    def devices(self):
        return dict(devices=[dict(name='Virtual TH-D75', address='02:00:00:00:00:75')])

    def save_configuration(self, data):
        with self.guard:
            if not self.running or self.scenario != 'first-setup' or self.radio.connected:
                raise ValueError('Use first-setup while stopped')
            cfg = config.validate(data)
            if cfg['reflector'] and cfg['reflector'][:6] not in self.hosts:
                raise ValueError('Choose a virtual reflector')
            self.cfg = cfg
            return self.configuration()

    def lifecycle(self, body):
        with self.guard:
            if (not self.running or not isinstance(body, dict) or self.scenario != 'first-setup'
                    or not self.cfg or body.get('action') not in ('start', 'stop')):
                raise ValueError('Configure the virtual station first')
            start = body['action'] == 'start'
            if start:
                self.store.desired = self.cfg['reflector'] or None
            self.event(dict(event='bluetooth_on' if start else 'bluetooth_off'))
            key = self.tasks.create(body['action'])
            self.tasks.set(key, 'completed', 'Virtual radio only')
            return dict(task_id=key, queued=False)

    def change_settings(self, data):
        with self.guard:
            return super().change_settings(data)

    def enqueue(self, data):
        with self.guard:
            self.sync()
            if not self.running or not isinstance(data, dict):
                raise ValueError('Demo stopped or invalid command')
            action = data.get('action')
            if action == 'hosts_update':
                if self.update:
                    raise ValueError('Update pending')
                key = self.tasks.create(action)
                self.tasks.set(key, 'running')
                self.update = (self.clock + 1500, key)
                return dict(task_id=key, queued=False)
            if action not in ('link', 'unlink', 'info', 'preview'):
                raise ValueError('Unsupported demo command')
            return super().enqueue(data)

    def finish_stream(self):
        if self.stream:
            if self.stream[0] == 'rx_start':
                self.session.end_network_rx(self.now)
            else:
                self.session.feed(EOT, self.now)
            self.stream = None

    def event(self, data):
        op = data.get('event')
        target = data.get('reflector', data.get('target', self.session.link.target or 'REF030C'))
        if not isinstance(target, str) or not ALL_RE.fullmatch(target) or target[:6] not in self.hosts:
            raise ValueError('Invalid virtual reflector')
        s, link = self.session, self.session.link
        result = {}
        if op in ('rx_start', 'tx_start'):
            if str(data.get('protocol', self.hosts[target[:6]][0])).lower() != self.hosts[target[:6]][0]:
                raise ValueError('Protocol differs from virtual catalog')
            call, suffix = data.get('callsign', 'N0CALL'), data.get('suffix', 'DEMO')
            seconds = data.get('duration_seconds', 8)
            if type(seconds) not in (int, float) or not 0 < seconds <= 180:
                raise ValueError('Invalid duration')
            duration = data.get('duration_ms', int(seconds*1000))
            if (not self.radio.connected or not link.online or type(duration) is not int or
                    not 20 <= duration <= 180000 or not re.fullmatch('[A-Z0-9/]{1,8}', call)
                    or not re.fullmatch('[A-Z0-9 ]{0,4}', suffix) or call == self.callsign):
                raise ValueError('Invalid stream or transport offline')
            self.finish_stream()
            s.stop_audio()
            if not link.linked or link.target != target:
                link.request(target, self.now)
                link.transition('rw', self.now)
            if op == 'rx_start':
                body = (bytes(3) + module_field(target)*2 + b'CQCQCQ  ' +
                        call.ljust(8).encode() + suffix.ljust(4).encode())
                link.sid = next(i for i in range(1, 65536) if i not in s.recent_tx)
                s.network_dv(('header', link.sid, body), self.now)
            else:
                s.feed(make_header(self.callsign), self.now)
            self.stream = (op, self.clock, self.clock + duration)
        elif op in ('rx_stop', 'tx_stop'):
            if self.stream and self.stream[0][:2] == op[:2]:
                self.finish_stream()
        elif op == 'bluetooth_off':
            self.finish_stream()
            self.audio.flush()
            self.radio.connected = False
            self.metrics.disconnected()
        elif op == 'bluetooth_on':
            if not self.radio.connected:
                self.connect()
        elif op in ('link', 'unlink', 'info', 'hosts_update'):
            result = self.enqueue(dict(action=op, **({'target': target} if op == 'link' else {})))
        elif op == 'cancel':
            self.commands.cancel(data.get('task_id'))
        elif op == 'echo' and self.radio.connected:
            self.finish_stream()
            s.handle_command('       E', [frame(0x11, SILENCE+NULL_SLOW)] * 150, self.now)
        elif op in ('loss', 'recover'):
            self.finish_stream()
            link.online = op == 'recover'
            if link.target:
                link.request(link.target, self.now)
        elif op == 'jitter':
            self.metrics.jitter = 36
            self.metrics.missing += 7
        elif op == 'overrun' and s.rx_id is not None:
            for _ in range(32):
                s.network_dv(('voice', link.sid, (s.rx_next_seq or 0, SILENCE+NULL_SLOW)), self.now)
            self.stream = None
        else:
            raise ValueError('Unknown or unavailable demo event')
        self.events.append(dict(ms=self.clock, event=op))
        self.publish_now()
        return result

    def step(self):
        while self.plan and self.plan[0][0]*1000 <= self.clock:
            row = self.plan.popleft()
            try:
                self.event(dict(event=row[1], callsign=row[2] if len(row)>2 else 'N0CALL'))
            except ValueError as exc:
                self.record(str(exc))
        if self.update and self.clock >= self.update[0]:
            self.hosts = dict(self.hosts, REF099=('dplus', 'demo.invalid', 0))
            self.session.link.hosts = self.hosts
            self.tasks.set(self.update[1], 'completed', 'Virtual catalog applied')
            self.update = None
        s = self.session
        if not self.radio.connected:
            return
        if self.stream:
            op, start, end = self.stream
            if self.clock >= end:
                self.finish_stream()
            else:
                seq = ((self.clock-start)//20) % 21
                payload = SILENCE + (NULL_SLOW if seq else SYNC)
                if op == 'rx_start':
                    s.network_dv(('voice', s.link.sid, (seq, payload)), self.now)
                else:
                    s.feed(frame(0x11, payload), self.now)
        self.process(self.store, s, self.now)
        # Avoid losing a whole step to floating-point rounding at a deadline.
        if abs(s.rx_due - self.now) < 1e-8:
            s.rx_due = self.now
        s.tick(self.now)

    def advance(self, ms):
        self.stepping = True
        try:
            for _ in range(ms//20):
                self.clock += 20
                self.step()
        finally:
            self.stepping = False
        self.publish_now()

    def sync(self):
        if self.running and not self.manual and not self.stepping:
            now = monotonic()
            ms = int((now-self.last)*50)*20
            self.last += ms/1000
            self.advance(min(ms, 60000))

    def status(self):
        with self.guard:
            self.sync()
            result = super().status()
            if self.scenario == 'first-setup':
                result['managed'] = self.configuration()
            result.update(demo=True, api_version=1, running=self.running, scenario=self.scenario,
                          clock_ms=self.clock, manual=self.manual,
                          virtual_radio_frames=self.radio.frames, virtual_network_frames=self.session.link.frames,
                          host_update=dict(enabled=True, running=bool(self.update), allow_download=True))
            return result

    def demo_api(self, path, body=None):
        with self.guard:
            self.sync()
            if body is None:
                if path == 'status':
                    return self.status()
                if path == 'scenarios':
                    return dict(scenarios=list(SCENARIOS))
                if path == 'tasks':
                    return dict(tasks=self.tasks.snapshot())
                if path == 'events':
                    return dict(events=list(self.events))
            elif not isinstance(body, dict):
                raise ValueError('Expected JSON object')
            elif path == 'reset':
                self.reset()
            elif path == 'stop':
                self.finish_stream()
                for row in self.tasks.snapshot():
                    self.tasks.set(row['id'], 'cancelled', 'Demo stopped')
                self.update = None
                self.close_tasks()
                self.audio.configure({"enabled": False})
                self.running = self.radio.connected = False
                self.publish_now()
            elif path in ('scenario', 'start'):
                name = body.get('scenario', body.get('name'))
                if name is not None and name not in SCENARIOS:
                    raise ValueError('Unknown scenario')
                self.reset()
                self.scenario = name
                self.plan = deque(SCENARIOS.get(name, ()))
                self.step()
                self.publish_now()
            elif path == 'event' and self.running:
                return dict(self.event(body), ok=True, clock_ms=self.clock)
            elif path == 'advance' and self.running:
                ms = body.get('ms', body.get('milliseconds'))
                if type(ms) is not int or not 0 <= ms <= 60000 or ms % 20:
                    raise ValueError('Use 0..60000 ms in 20 ms steps')
                self.advance(ms)
            else:
                raise ValueError('Invalid demo operation')
            return self.status()


def verify_http(port, token):
    """Exercise the actual local HTTP server, including authentication."""
    from http.client import HTTPConnection
    import json

    def request(path, expected=200, auth=True, body=None):
        conn = HTTPConnection('127.0.0.1', port, timeout=5)
        try:
            headers = {'Authorization': 'Bearer '+token} if auth else {}
            if body is not None:
                headers['Content-Type'] = 'application/json'
            conn.request('GET' if body is None else 'POST', path,
                         None if body is None else json.dumps(body), headers)
            reply = conn.getresponse()
            content = reply.read()
            if reply.status != expected:
                raise RuntimeError('Demo HTTP check: {} returned {}'.format(path, reply.status))
            return content
        finally:
            conn.close()

    if b'demo-banner' not in request('/', auth=False):
        raise RuntimeError('Demo Dashboard assets missing')
    prefix = '/api/demo/v1/'
    request(prefix+'status', expected=401, auth=False)
    request(prefix+'scenario', body={'name':'qso'})
    for ms, call in ((400, 'N0CALL'), (9000, 'N0DEMO'), (9000, 'N0XYZ')):
        state = json.loads(request(prefix+'advance', body={'ms':ms}))
        if not state.get('demo') or state['current_station']['callsign'] != call:
            raise RuntimeError('Unexpected demo station')
    return True


def main(argv, window=False):
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('--demo', action='store_true', required=True)
    parser.add_argument('--port', '--web-port', type=int, default=8765)
    parser.add_argument('--demo-profile', choices=['default']+list(SCENARIOS), default='default')
    parser.add_argument('--demo-manual', action='store_true')
    parser.add_argument('--demo-check', action='store_true', help='Run local authenticated HTTP smoke test and exit')
    parser.add_argument('--web-language', choices=['zh_CN','en_US'], default='zh_CN')
    parser.add_argument('--web-token-file')
    parser.add_argument('--demo-reopen-file', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.demo_reopen_file and (not window or not args.demo_reopen_file.is_absolute() or args.demo_reopen_file.name != "reopen" or not args.demo_reopen_file.parent.name.startswith("d75demo-")):
        parser.error('Invalid launcher reopen signal')
    if not 0 <= args.port <= 65535:
        parser.error('Invalid Web port')
    token = load_web_token(args.web_token_file) if args.web_token_file else secrets.token_urlsafe(32)
    demo = Demo(args.demo_manual or args.demo_check, args.web_language)
    stopped = threading.Event()
    server = thread = pump_thread = None

    def pump():
        while not stopped.wait(.01):
            with demo.guard:
                demo.sync()

    try:
        if args.demo_profile != 'default':
            demo.demo_api('scenario', dict(name=args.demo_profile))
        server, thread = serve_web(demo, '127.0.0.1', 0 if args.demo_check else args.port, token)
        if args.demo_check:
            verify_http(server.server_port, token)
            print('PASS: packaged Demo HTTP, authentication and QSO replay', flush=True)
            return 0
        if not demo.manual:
            pump_thread = threading.Thread(target=pump, daemon=True)
            pump_thread.start()
        url = 'http://127.0.0.1:{}/'.format(server.server_port)
        if window:
            import tkinter as tk
            from tkinter import ttk
            import webbrowser
            root = tk.Tk()
            from d75gateway.launcher.demo_process import consume_reopen
            from d75gateway.launcher.localization import translate
            tr = lambda value: translate(args.web_language, value)
            root.title('D75Gateway - ' + tr('Offline demo'))
            root.resizable(False, False)
            ttk.Label(root, text=tr('Offline demo')).pack(padx=32, pady=12)
            ttk.Label(root, text=tr('No radio or public reflector')).pack(padx=16)
            scene = tk.StringVar(value=args.demo_profile if args.demo_profile != 'default' else 'introduction')
            ttk.Combobox(root, textvariable=scene, state='readonly', values=list(SCENARIOS)).pack(fill='x', padx=20, pady=8)
            def choose():
                demo.demo_api('scenario', {'name':scene.get()})
            ttk.Button(root, text=tr('Run scenario'), command=choose).pack(fill='x', padx=20)
            def launch():
                with demo.guard:
                    demo.ticket = secrets.token_urlsafe(32)
                    demo.ticket_until = monotonic()+90
                    login_url = url+'#ticket='+demo.ticket
                webbrowser.open(login_url, new=2)
            ttk.Button(root, text=tr('Dashboard'), command=launch).pack(fill='x', padx=20, pady=8)
            ttk.Button(root, text=tr('Exit demo'), command=root.destroy).pack(fill='x', padx=20, pady=(0,12))
            def watch_parent():
                action = consume_reopen(args.demo_reopen_file)
                if action == 'exit':
                    root.destroy(); return
                if action == 'reopen':
                    root.deiconify(); root.lift(); launch()
                root.after(250, watch_parent)
            if args.demo_reopen_file:
                root.after(250, watch_parent)
            root.after(0, launch)
            root.mainloop()
        else:
            print('DEMO '+url, flush=True)
            if not args.web_token_file:
                print('One-time login (90 s): '+url+'#ticket='+demo.ticket, flush=True)
            thread.join()
    except KeyboardInterrupt:
        pass
    finally:
        stopped.set()
        if pump_thread:
            pump_thread.join(timeout=3)
        if server:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)
        demo.audio.close()
    return 0
