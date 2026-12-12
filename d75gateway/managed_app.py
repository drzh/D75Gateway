"""Loopback-only managed application and shared listener ownership."""
from contextlib import contextmanager
from pathlib import Path
import argparse
import signal
import threading
import webbrowser

from d75gateway.controller import ManagedController
from d75gateway.platform_io import exclusive_file_lock
from d75gateway.resource_setup import DEFAULT_DATA_DIR
from d75gateway.web.server import serve_web
from d75gateway.windows_app import create_token


@contextmanager
def application(data=DEFAULT_DATA_DIR, port=8765, radio_transport=None):
    data = Path(data)
    data.mkdir(parents=True, exist_ok=True)
    with exclusive_file_lock(data / 'launcher.lock'):
        token = create_token(data / 'web.token')
        controller = ManagedController(data, radio_transport=radio_transport)
        server = thread = None
        try:
            server, thread = serve_web(controller, '127.0.0.1', port, token)
            url = 'http://127.0.0.1:{}'.format(server.server_port)
            controller.logger.info('Local management listening on %s', url)
            yield controller, url, token
        finally:
            # Stop the listener first so no new browser commands can start work.
            if server:
                server.shutdown()
                server.server_close()
                thread.join(timeout=3)
            controller.close()


def open_dashboard(controller, url, settings=False):
    ticket = controller.issue_ticket()
    # Browser exchanges this one-use ticket for the bearer on the loopback
    # server. No persistent access token appears in the URL or process args.
    suffix = '&page=settings' if settings else ''
    return webbrowser.open(url + '/#ticket=' + ticket + suffix, new=2)


def headless(argv=None):
    parser = argparse.ArgumentParser(description='Start the local Web configuration and lifecycle manager without a desktop GUI.')
    parser.add_argument('--data-dir', type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument('--web-port', type=int, default=8765)
    parser.add_argument('--no-auto-start', action='store_true')
    parser.add_argument('--open-browser', action='store_true')
    args = parser.parse_args(argv)
    if not 1 <= args.web_port <= 65535:
        parser.error('Invalid Web port')
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    try:
        with application(args.data_dir, args.web_port) as (controller, url, _token):
            print('Dashboard: ' + url, flush=True)
            print('Private access token file: ' + str(args.data_dir / 'web.token'), flush=True)
            print('Press Ctrl+C to stop the application.', flush=True)
            cfg = controller.configuration()
            if cfg['configured'] and cfg['config']['auto_connect'] and not args.no_auto_start:
                controller.start()
            if args.open_browser:
                open_dashboard(controller, url, settings=not cfg['configured'])
            stop.wait()
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, 'ERROR: {}\n'.format(exc))
