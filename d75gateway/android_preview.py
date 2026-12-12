"""Android management entry points, called on a native service worker."""
import secrets
import threading
import time
from d75gateway.android_transport import AndroidRadioTransport
from d75gateway.managed_app import application


class DashboardSession:
    """Short-lived launcher handle; issue a fresh single-use ticket per view.

    No persistent bearer is returned to the Activity. Invalidate the handle
    before the managed listener closes, including failed startup and stop.
    """
    def __init__(self, controller, url, bridge):
        self.controller = controller
        self.url = url
        self.bridge = bridge
        self.lock = threading.Lock()
        self.closed = False

    def dashboard_url(self):
        with self.lock:
            if self.closed or self.bridge.isStopping():
                raise RuntimeError('Android service is stopping')
            page = '' if self.controller.configuration()['configured'] else '&page=settings'
            # A fresh query forces a full document load, even when the same
            # WebView opens another ticket on the existing listener.
            return self.url + '/?view=' + secrets.token_urlsafe(12) + '#ticket=' + self.controller.issue_ticket() + page

    def close(self):
        with self.lock:
            self.closed = True


def _run(data, bridge, ui, service=False):
    # Ephemeral loopback listener. No automatic radio/TX startup: the operator
    # must still start the shared worker explicitly from the dashboard.
    with application(data, 0, radio_transport=AndroidRadioTransport(bridge)) as (controller, url, _):
        session = DashboardSession(controller, url, bridge)
        try:
            if bridge.isStopping():
                return
            if service:
                ui.sessionReady(session)
            else:
                ui.ready(session.dashboard_url())
            while not bridge.isStopping():
                time.sleep(.1)
        finally:
            session.close()


def run(data, bridge, ui):
    """Compatibility entry point for foreground preview and offline tests."""
    _run(data, bridge, ui)


def run_service(data, bridge, ui):
    """One management lifetime owned by the native started service."""
    _run(data, bridge, ui, service=True)
