"""Bounded asynchronous IPv4 resolver."""

import socket
import threading

class AsyncIPv4Resolver:
    """At most one running lookup and one replaceable pending lookup.

    A blocked system DNS call never blocks the radio event loop. Results are
    tagged with opaque request tokens, so a late answer cannot change a link.
    The daemon is process-scoped (not a new thread on every Bluetooth retry).
    """
    def __init__(self, lookup=None):
        self.lookup = lookup or self._lookup
        self.cv = threading.Condition()
        self.pending, self.result = None, None
        self.closed = False
        threading.Thread(target=self._worker, name='d75-dns', daemon=True).start()

    @staticmethod
    def _lookup(host):
        return socket.getaddrinfo(host, None, socket.AF_INET,
                                  socket.SOCK_DGRAM)[0][4][0]

    def submit(self, host):
        token = object()
        with self.cv:
            self.pending = (token, host)
            self.result = None
            self.cv.notify()
        return token

    def poll(self, token):
        with self.cv:
            if self.result is not None and self.result[0] is token:
                _, ip, error = self.result
                self.result = None
                return ip, error
            return None

    def close(self):
        with self.cv:
            self.closed = True
            self.pending = self.result = None
            self.cv.notify_all()

    def _worker(self):
        while True:
            with self.cv:
                while self.pending is None and not self.closed:
                    self.cv.wait()
                if self.closed:
                    return
                token, host = self.pending
                self.pending = None
            try:
                ip = self.lookup(host)
                socket.inet_pton(socket.AF_INET, ip)
                result = (token, ip, None)
            except (OSError, ValueError, IndexError, TypeError) as exc:
                result = (token, None, str(exc))
            with self.cv:
                if self.closed:
                    return
                self.result = result
