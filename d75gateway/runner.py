"""Bluetooth ownership, signal handling and event loops."""

from contextlib import contextmanager
import logging
import signal
import socket
import sqlite3
import subprocess
import time
import threading
from pathlib import Path

from d75gateway.audio import web_banks
from d75gateway.bluetooth_devices import connection_hint, paired_devices
from d75gateway.monitoring import SystemMonitor
from d75gateway.network_metrics import NetworkMetrics
from d75gateway.platform_io import IS_WINDOWS, monotonic, radio_lock, require_rfcomm, wait_readable
from d75gateway.history import HistoryStore, SessionHistory
from d75gateway.radio_transport import RadioTransport
from d75gateway.hosts import load_multi_hosts
from d75gateway.host_update import HostCatalog, HostUpdater, refresh_hosts
from d75gateway.resource_setup import HOST_FILES, import_available_hosts
from d75gateway.resolver import AsyncIPv4Resolver
from d75gateway.sessions.local import Session
from d75gateway.sessions.recovery import RecoverySession
from d75gateway.state import LinkStateStore
from d75gateway.web.control import WebControl, WebLogHandler
from d75gateway.web.server import load_web_token, serve_web
from d75gateway.web.session import WebSession


def ensure_stopped():
    if IS_WINDOWS:
        # Windows has no systemd. The named radio lock excludes our own processes.
        return
    # An uninstalled D75Link service is legitimate; ambiguous failures are not.
    result = subprocess.run(['systemctl', 'show', '--property=LoadState',
                             '--property=ActiveState', 'd75link.service'],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            universal_newlines=True, timeout=5)
    state = dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)
    load, active = state.get('LoadState'), state.get('ActiveState')
    if load == 'not-found' and active == 'inactive' and result.returncode in (0, 1, 4):
        return
    if result.returncode == 0 and load in ('loaded', 'masked') and active == 'inactive':
        return
    raise RuntimeError('D75Link is not confirmed inactive or absent; stop it before running')


class DesktopRadioTransport(RadioTransport):
    """Keep the original desktop socket, lock and timing behavior."""
    def validate(self):
        require_rfcomm()

    def ownership(self, address):
        return radio_lock(address)

    def check_available(self):
        ensure_stopped()

    @contextmanager
    def connect(self, address, stopping):
        with socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM,
                           socket.BTPROTO_RFCOMM) as sock:
            sock.settimeout(10)
            sock.connect((address, 2))
            sock.settimeout(.5)
            yield sock

    def readable(self, stream, udp, timeout):
        return wait_readable([stream] + ([udp] if udp is not None else []), timeout)

    def devices(self):
        return paired_devices()


def radio_transport(args):
    supplied = getattr(args, 'radio_transport', None)
    return supplied if supplied is not None else DesktopRadioTransport()


def run_radio(args, bank):
    transport = radio_transport(args)
    transport.validate()
    with transport.ownership(args.address):
        _run_radio(args, bank, transport)


def _run_radio(args, bank, transport):
    logger = logging.getLogger('d75-local')
    stopping = [False]
    def stop(signum, stack):
        stopping[0] = True
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    delay = 1
    while not stopping[0]:
        # Fail closed on each new connection. Never change the old service here.
        transport.check_available()
        try:
            logger.info('Connecting to TH-D75 radio transport')
            with transport.connect(args.address, lambda: stopping[0]) as sock:
                delay = 1
                session = Session(bank, args.callsign, sock.sendall, logger.info,
                                  args.demo_links, not args.no_startup_announcement,
                                  args.local_module, args.max_echo_seconds)
                session.start(monotonic())
                try:
                    while not stopping[0]:
                        readable = transport.readable(sock, None, session.timeout(monotonic()))
                        if readable:
                            chunk = sock.recv(4096)
                            if not chunk:
                                raise ConnectionError('Radio disconnected')
                            session.feed(chunk, monotonic())
                        session.tick(monotonic())
                finally:
                    try:
                        session.stop_audio()
                    except OSError:
                        pass
        except OSError as exc:
            if not stopping[0]:
                logger.warning('Bluetooth unavailable: %s; retry in %ds', exc, delay)
        if not stopping[0]:
            until = monotonic() + delay
            while not stopping[0] and monotonic() < until:
                time.sleep(min(0.2, max(0, until - monotonic())))
            delay = min(30, delay * 2)
    logger.info('Stopped; no reflector traffic was sent')


def prepare_hosts(args, logger):
    """Prefer a usable local catalog; only bootstrap synchronously if necessary."""
    directory = Path(args.hosts_dir)
    if not args.external_hosts:
        import_available_hosts(directory, log=logger.info)
    missing = any(not (directory / name).is_file() for name in HOST_FILES)
    try:
        entries = load_multi_hosts(directory, args.xlx_protocol)
    except ValueError:
        entries = {}
    target = args.reflector[:6] if args.reflector else None
    if entries and (not target or target in entries):
        if missing:
            logger.warning('Partial local Hosts catalog: %s names; continuing with available addresses', len(entries))
        return HostCatalog(entries), missing
    if args.host_updates_enabled and missing:
        logger.info('Bootstrapping missing Hosts before Bluetooth startup')
        try:
            refresh_hosts(directory, missing_only=True, sources=args.hosts_source)
        except (OSError, ValueError) as exc:
            logger.warning('Hosts bootstrap failed: %s', exc)
            raise ValueError('No usable catalog for requested startup target; import local Hosts '
                             'with resource_setup --hosts-from DIR, or start without --reflector. '
                             'Download error: {}'.format(exc)) from exc
        entries = load_multi_hosts(directory, args.xlx_protocol)
    if not entries:
        raise ValueError('No usable Hosts; import local files with resource_setup --hosts-from DIR')
    if target and target not in entries:
        raise ValueError('CLI reflector missing in host files: ' + args.reflector)
    return HostCatalog(entries), False


def run_ref(args, bank):
    logger = logging.getLogger('d75-gateway')
    if IS_WINDOWS:
        info = time.get_clock_info('perf_counter')
        logger.info('Windows high-resolution voice timing: %s (clock resolution %.3f ms)',
                    info.implementation, info.resolution * 1000)
    hosts, incomplete = prepare_hosts(args, logger)
    transport = radio_transport(args)
    transport.validate()
    with transport.ownership(args.address):
        args.radio_transport = transport
        history, history_error = None, None
        if not args.no_history:
            try:
                history = HistoryStore(args.history_file, args.history_days, logger.warning)
                logger.info('Local QSO history: %s (retention: %s days; 0 = unlimited)', args.history_file, args.history_days)
            except (OSError, ValueError, sqlite3.Error) as exc:
                history_error = str(exc)[:200]
                logger.warning('History unavailable; gateway continues: %s', history_error)
        try:
            _run_recovery(args, bank, hosts, logger, incomplete, history, history_error)
        finally:
            if history:
                history.close()


def _run_recovery(args, bank, hosts, logger, incomplete=False, history=None, history_error=None):
    transport = radio_transport(args)
    managed = getattr(args, 'managed', None)
    stopping = managed.stop_event if managed else threading.Event()
    if not managed:
        def stop(signum, stack):
            stopping.set()
        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
    store = LinkStateStore(args.state_file, args.callsign, args.local_module,
                           args.reflector, hosts, logger.info, args.force_reflector)
    resolver = AsyncIPv4Resolver()
    updater = HostUpdater(args.hosts_dir, args.xlx_protocol, args.hosts_update_hours if args.host_updates_enabled else 0,
                          logger.info, sources=args.hosts_source, initial_refresh=incomplete,
                          allow_download=args.host_updates_enabled)
    def update_catalog(now, session=None):
        if updater:
            # Keep a removed active/desired target for this process, without reconnecting
            # or changing any in-flight stream. New requests use the new catalog.
            keep = [store.desired[:6] if store.desired else None]
            if session and session.link.target:
                keep.append(session.link.target[:6])
            updater.tick(hosts, now, keep)
    web = server = web_thread = handler = monitor = None
    metrics = NetworkMetrics()
    if args.web:
        banks = web_banks(args.audio_dir, args.voice_dir, bank, args.language, logger.info)
        web = WebControl(hosts, banks, args.language, args.web_settings_file, args.callsign, logger.info, args.web_language, updater=updater, history=history, history_error=history_error)
        web.metrics = metrics
        if managed or args.web_bind == '127.0.0.1':
            from d75gateway.rx_audio import local_monitor
            web.audio = local_monitor(getattr(transport, 'bridge', None), args.data_dir, logger.warning)
        if managed:
            web.monitor = managed.monitor
            managed.attach(web)
        else:
            monitor = web.monitor = SystemMonitor(args.data_dir, history_path=args.history_file)
            server, web_thread = serve_web(web, args.web_bind, args.web_port, load_web_token(args.web_token_file))
        handler = WebLogHandler(web); logger.addHandler(handler)
        if server:
            logger.info('Web dashboard listening on http://%s:%s (trusted LAN only)', args.web_bind, args.web_port)
        web.publish(store, None, monotonic(), True)
    delay = 1
    try:
        while not stopping.is_set():
            transport.check_available()
            connected_at = None
            store.flush(monotonic())
            update_catalog(monotonic())
            try:
                logger.info('Connecting TH-D75 radio transport')
                with transport.connect(args.address, stopping.is_set) as radio:
                    if stopping.is_set():
                        break
                    connected_at = monotonic()
                    metrics.radio(connected_at)
                    session_args = (bank, args.callsign, radio.sendall, logger.info, hosts,
                                    store, resolver, args.enable_tx, not args.no_startup_announcement,
                                    args.local_module, args.max_echo_seconds)
                    s = WebSession(web, *session_args) if web else RecoverySession(*session_args)
                    s.history = SessionHistory(history) if history else None
                    s.metrics = metrics
                    try:
                        network_tick = getattr(transport, 'network_tick', None)
                        s.start(monotonic())
                        if web: web.publish(store, s, monotonic(), True)
                        while not stopping.is_set():
                            udp = s.link.sock
                            ready = transport.readable(radio, udp, s.timeout(monotonic()))
                            if radio in ready:
                                chunk = radio.recv(4096)
                                if not chunk:
                                    raise ConnectionError('Bluetooth disconnected')
                                s.feed(chunk, monotonic())
                            if udp is not None and udp in ready and s.link.sock is udp:
                                s.link.receive(monotonic())
                            update_catalog(monotonic(), s)
                            if web: web.process(store, s, monotonic())
                            if network_tick:
                                network_tick(s, monotonic())
                            s.flush_when_idle(monotonic())
                            s.tick(monotonic())
                            if web: web.publish(store, s, monotonic())
                    finally:
                        try:
                            s.shutdown(monotonic())
                        except OSError:
                            s.link.close()
                        finally:
                            if s.history:
                                s.history.finish(monotonic())
                        store.flush(monotonic())
                        if web and hasattr(web, 'audio'):
                            web.audio.flush()
                        metrics.disconnected()
                        if web: web.publish(store, None, monotonic(), True)
            except OSError as exc:
                if not stopping.is_set():
                    if connected_at is not None and monotonic() - connected_at >= 15:
                        delay = 1
                    logger.warning('Bluetooth/session unavailable: %s; retry in %ds', exc, delay)
                    hint = connection_hint(exc)
                    if hint:
                        logger.warning(hint)
            until = monotonic() + delay
            while not stopping.is_set() and monotonic() < until:
                update_catalog(monotonic())
                if web:
                    now = monotonic(); web.process(store, None, now)
                    store.flush(now); web.publish(store, None, now)
                time.sleep(min(.2, max(0, until - monotonic())))
            delay = min(30, delay * 2)
    finally:
        store.flush(monotonic(), force=True)
        if server:
            server.shutdown(); server.server_close(); web_thread.join(timeout=2)
        if handler:
            logger.removeHandler(handler)
        resolver.close()
        if web:
            if hasattr(web, 'audio'):
                web.audio.close()
            web.close_tasks()
        if updater:
            updater.close()
        if monitor:
            monitor.close()
    logger.info('Gateway stopped')
