"""Console-free Windows entry. Never rely on inherited standard streams."""
import logging
import os
from pathlib import Path
import sys
import traceback
from contextlib import contextmanager


@contextmanager
def standard_streams(directory):
    """PyInstaller windowed bootloaders may supply None for all three streams."""
    originals = (sys.stdin, sys.stdout, sys.stderr)
    streams = []
    try:
        if sys.stdin is None:
            sys.stdin = open(os.devnull, 'r', encoding='utf-8'); streams.append(sys.stdin)
        if sys.stdout is None or sys.stderr is None:
            try:
                directory = Path(directory)
                directory.mkdir(parents=True, exist_ok=True)
                path = directory / 'launcher-startup.log'
                if path.exists() and path.stat().st_size > 1024*1024:
                    os.replace(str(path), str(path.with_suffix('.log.1')))
                out = path.open('a', encoding='utf-8', buffering=1)
            except OSError:
                out = open(os.devnull, 'w', encoding='utf-8')
            streams.append(out)
            if sys.stdout is None: sys.stdout = out
            if sys.stderr is None: sys.stderr = out
        yield
    finally:
        sys.stdin, sys.stdout, sys.stderr = originals
        for stream in streams:
            stream.close()


def alert(message):
    # A native message box is also available if Tk initialization failed.
    if os.name == 'nt':
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, str(message), 'D75Gateway', 0x10)


def main():
    # Keep even windowed startup logs separate from the live gateway.
    folder = 'D75Gateway-Demo' if '--demo' in sys.argv[1:] else 'D75Gateway'
    directory = Path(os.environ.get('LOCALAPPDATA', str(Path.home() / 'AppData' / 'Local'))) / folder
    with standard_streams(directory):
        try:
            args = sys.argv[1:]
            if "--demo" in args:
                from d75gateway.demo import main as demo_main
                return demo_main(args, window=True)
            if args not in ([], ['--setup'], ['--minimized'], ['--gui-check']):
                alert('Use D75Gateway-CLI.exe for command-line operations.')
                return 2
            from d75gateway.windows_app import main as entry
            entry()
            return 0
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 1
            # Build smoke tests must fail promptly instead of opening a dialog.
            if code and sys.argv[1:] != ['--gui-check'] and '--demo-check' not in sys.argv[1:]:
                alert('Startup failed. See launcher-startup.log in ' + folder + '.')
            return code
        except Exception:
            traceback.print_exc()
            if sys.argv[1:] != ['--gui-check'] and '--demo-check' not in sys.argv[1:]:
                alert('Unable to start D75Gateway. See launcher-startup.log in ' + folder + '.')
            return 1


if __name__ == "__main__":
    raise SystemExit(main())
