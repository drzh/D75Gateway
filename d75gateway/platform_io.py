"""Platform-specific ownership, durable writes and socket readiness.

Keep the Linux RFCOMM event loop intact. Windows uses the same CPython socket
API but cannot select sockets owned by different Winsock service providers
in one call. Neither backend requires a third-party Python package.
"""
from contextlib import contextmanager
import os
import select
import socket
import time


IS_WINDOWS = os.name == 'nt'
# CPython <= 3.12 on Windows uses a coarse GetTickCount64 monotonic clock.
# All gateway deadlines must share the same high-resolution clock domain.
monotonic = time.perf_counter if IS_WINDOWS else time.monotonic


def next_voice_due(previous_due, now, interval):
    """Correct small scheduling slips on Windows without sending bursts."""
    if not IS_WINDOWS:
        return now + interval
    return max(previous_due + interval, now + interval * 0.9)


def require_rfcomm():
    if not hasattr(socket, 'AF_BLUETOOTH') or not hasattr(socket, 'BTPROTO_RFCOMM'):
        raise RuntimeError('This Python/OS build does not provide Bluetooth Classic RFCOMM sockets')


@contextmanager
def radio_lock(address):
    name = 'd75gateway-' + address.upper().replace(':', '')
    if IS_WINDOWS:
        # Existence of the named mutex is the exclusive lock. Holding the
        # handle keeps the name alive; process exit releases it automatically.
        import ctypes
        from ctypes import wintypes
        api = ctypes.WinDLL('kernel32', use_last_error=True)
        api.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
        api.CreateMutexW.restype = wintypes.HANDLE
        api.CloseHandle.argtypes = (wintypes.HANDLE,)
        api.CloseHandle.restype = wintypes.BOOL
        ctypes.set_last_error(0)
        handle = api.CreateMutexW(None, False, 'Global\\' + name)
        error = ctypes.get_last_error()
        if not handle:
            raise OSError(error, 'Cannot acquire gateway radio mutex')
        try:
            if error == 183:  # ERROR_ALREADY_EXISTS
                raise RuntimeError('Radio is locked by another gateway; stop it first')
            yield
        finally:
            api.CloseHandle(handle)
    else:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as guard:
            try:
                guard.bind('\0' + name)
            except OSError as exc:
                raise RuntimeError('Cannot acquire gateway lock for this radio: {}'.format(exc)) from exc
            yield


@contextmanager
def exclusive_file_lock(path):
    """Nonblocking cross-process lock, using one persistent lock file."""
    with path.open('a+b') as guard:
        if IS_WINDOWS:
            import msvcrt
            guard.seek(0)
            try:
                # Windows supports byte-range locks beyond EOF.
                msvcrt.locking(guard.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                # ERROR_LOCK_VIOLATION maps to EACCES/EAGAIN on the CRT.
                import errno
                if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                    raise
                raise BlockingIOError('File lock already held') from exc
            try:
                yield
            finally:
                guard.seek(0)
                msvcrt.locking(guard.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield


def sync_parent(path):
    """Flush directory metadata on POSIX; Windows has no POSIX directory fd.

    The caller already fsyncs the temporary file and atomically replaces it.
    This does not claim power-loss durability for Windows directory metadata.
    """
    if not IS_WINDOWS:
        fd = os.open(str(path.parent), os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def wait_readable(sockets, timeout):
    """Return readable sockets, never mix Winsock providers in select()."""
    if not IS_WINDOWS:
        return select.select(sockets, [], [], timeout)[0]
    deadline = monotonic() + max(0.0, timeout)
    while True:
        ready = [s for s in sockets if select.select([s], [], [], 0)[0]]
        remaining = deadline - monotonic()
        if ready or remaining <= 0:
            return ready
        # The packaged Python (3.12) has a high-resolution Windows sleep.
        # Avoid provider-specific blocking select() timeout quantization.
        # Poll all providers, including a single Bluetooth socket.
        time.sleep(min(0.001, remaining))
