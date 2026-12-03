"""Windows tray icon adapter. Optional dependencies are bundled at build time."""
import threading


class Tray:
    def __init__(self, events):
        import pystray
        from PIL import Image, ImageDraw
        self.ready = threading.Event()
        image = Image.new('RGBA', (64, 64), '#123149')
        draw = ImageDraw.Draw(image)
        draw.line((32, 29, 32, 54), fill='white', width=5)
        draw.line((20, 54, 44, 54), fill='white', width=4)
        draw.ellipse((27, 24, 37, 34), fill='#83dfc2')
        for inset in (6, 15):
            draw.arc((inset, inset, 64-inset, 64-inset), 200, 340, fill='#83dfc2', width=4)
        def event(name):
            def callback(*_):
                events.put(name)
            return callback
        self.icon = pystray.Icon('D75Gateway', image, 'D75Gateway', menu=pystray.Menu(
            pystray.MenuItem('Show launcher', event('show'), default=True),
            pystray.MenuItem('Open Dashboard', event('dashboard')),
            pystray.MenuItem('Start Gateway', event('start')),
            pystray.MenuItem('Stop Gateway', event('stop')),
            pystray.MenuItem('View Logs', event('logs')),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem('Exit D75Gateway', event('exit'))))
        def setup(icon):
            icon.visible = True
            self.ready.set()
        def run():
            try:
                self.icon.run(setup)
            finally:
                self.ready.clear()
        self.thread = threading.Thread(target=run, name='windows-tray', daemon=True)
        self.thread.start()

    def set_status(self, title):
        try:
            if self.icon.title != title:
                self.icon.title = title[:100]
        except (OSError, RuntimeError):
            pass

    def close(self):
        if self.thread.is_alive() and self.ready.is_set():
            self.icon.stop()
        self.thread.join(timeout=2)
