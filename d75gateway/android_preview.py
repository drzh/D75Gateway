"""Foreground-only Android preview entry point, called on a native worker."""
import time
from d75gateway.android_transport import AndroidRadioTransport
from d75gateway.managed_app import application


def run(data, bridge, ui):
    # Ephemeral loopback listener; a one-use launch ticket authenticates WebView.
    # No auto-start: preview always requires the operator to start explicitly.
    with application(data, 0, radio_transport=AndroidRadioTransport(bridge)) as (controller, url, _):
        if bridge.isStopping():
            return
        page = '' if controller.configuration()['configured'] else '&page=settings'
        ui.ready(url + '/#ticket=' + controller.issue_ticket() + page)
        while not bridge.isStopping():
            time.sleep(.1)
