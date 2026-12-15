"""Optional actual Tk widget/reopen smoke test; use xvfb-run on Linux, no browser or radio."""
import tempfile
from pathlib import Path
import threading
import tkinter as tk
from unittest.mock import patch
from urllib.parse import urlsplit

from d75gateway.controller import ManagedController
from d75gateway.launcher.windows_gui import Launcher
from d75gateway.demo import main


def test_launcher():
    with tempfile.TemporaryDirectory() as tmp:
        controller = ManagedController(Path(tmp))
        root = tk.Tk(); root.withdraw()
        try:
            with patch('d75gateway.launcher.windows_tray.Tray', side_effect=RuntimeError('test without tray')), \
                 patch('d75gateway.launcher.windows_gui.autostart_enabled', return_value=False):
                app = Launcher(root, controller, 'http://127.0.0.1:1', 'test')
            assert app.language == controller.dashboard_language()
            for language in ('en_US', 'zh_CN'):
                controller.change_settings({'ui_language':language}); app.sync_language(); root.update_idletasks()
                assert app.language == language
                for widget, key in app.localized:
                    assert widget.cget('text') == app.tr(key)
            app.toggle_language(); assert controller.dashboard_language() == 'en_US'
            assert str(app.decoder_btn.cget('state')) == 'normal'
            app.exiting = True; app.demo.close()
        finally:
            for callback in root.tk.call("after", "info"):
                root.after_cancel(callback)
            root.destroy(); controller.close()


def test_demo():
    with tempfile.TemporaryDirectory(prefix='d75demo-') as tmp:
        directory=Path(tmp); marker=directory/'reopen'; urls=[]
        def open_url(url, **kwargs):
            urls.append(url)
            if len(urls)==1:
                marker.touch()
            elif len(urls)==2:
                directory.rmdir()
            return True
        # Ensure a regression fails promptly instead of leaving a Tk window open.
        def watchdog():
            if directory.exists():
                if marker.exists(): marker.unlink()
                directory.rmdir()
        timer=threading.Timer(5, watchdog); timer.daemon=True; timer.start()
        try:
            with patch('webbrowser.open', side_effect=open_url):
                main(['--demo','--port','0','--web-language','en_US','--demo-reopen-file',str(marker)],window=True)
        finally: timer.cancel()
        assert len(urls)==2, urls
        a,b=map(urlsplit,urls)
        assert a.netloc == b.netloc and a.hostname=='127.0.0.1'
        assert a.fragment.startswith('ticket=') and b.fragment.startswith('ticket=') and a.fragment != b.fragment


if __name__ == '__main__':
    test_launcher(); test_demo(); print('PASS: real Tk launcher language widgets and Demo reopen with fresh ticket')
