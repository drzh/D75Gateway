"""Launcher-owned independent demo process with a private reopen signal."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def demo_command(language='zh_CN', signal=None):
    entry = [sys.executable] if getattr(sys, 'frozen', False) else [sys.executable, '-m', 'd75gateway.launcher.windowed_entry']
    args = entry + ['--demo', '--port', '0', '--demo-profile', 'qso', '--web-language', language]
    if signal is not None:
        args.extend(['--demo-reopen-file', str(signal)])
    return args


class DemoProcess:
    def __init__(self):
        self.process = None
        self.directory = None
        self.signal = None

    def open(self, language):
        if self.process is not None and self.process.poll() is None:
            # Touch is a coalesced event; the child consumes it on its UI thread.
            self.signal.touch()
            return 'reopened'
        self.close()
        self.directory = tempfile.TemporaryDirectory(prefix='d75demo-')
        self.signal = Path(self.directory.name)/'reopen'
        try:
            env = os.environ.copy()
            if getattr(sys, "frozen", False):
                env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
            self.process = subprocess.Popen(demo_command(language, self.signal), env=env)
        except OSError:
            self.close()
            raise
        return 'started'

    def close(self):
        # Removing the private directory requests graceful child exit. An
        # independently invoked demo has no such parent-owned directory.
        if self.directory is not None:
            self.directory.cleanup()
        self.directory = self.signal = None
        self.process = None


def consume_reopen(path):
    """Return reopen/idle/exit without reading or accepting arbitrary content."""
    path = Path(path)
    if not path.parent.is_dir():
        return 'exit'
    try:
        path.unlink()
        return 'reopen'
    except FileNotFoundError:
        return 'idle'
