"""Radio transport contract for desktop and future native mobile adapters.

This module intentionally imports no Android, Java, Bluetooth or GUI libraries.
The runner is the only owner of a connected stream. Platform implementations
must map transport failures to OSError and keep reads/writes bounded.
"""
from abc import ABC, abstractmethod


class RadioTransport(ABC):
    @abstractmethod
    def validate(self):
        """Fail before starting when the platform cannot provide the transport."""

    @abstractmethod
    def ownership(self, address):
        """Return a context manager for exclusive radio ownership."""

    @abstractmethod
    def check_available(self):
        """Check for competing platform services before each connection."""

    @abstractmethod
    def connect(self, address, stopping):
        """Return a context manager yielding a byte stream with recv/sendall.

        The stream must support partial reads, EOF and complete bounded writes.
        The adapter must close on exit (including exceptions), honor a bounded
        connection timeout and observe the stop predicate where possible.
        """

    @abstractmethod
    def readable(self, stream, udp, timeout):
        """Return a list containing readable stream and/or UDP objects.

        Return within timeout, or raise OSError. Do not consume either stream
        here, and do not assume the native radio has a selectable descriptor.
        """

    @abstractmethod
    def devices(self):
        """Return paired device dictionaries with name/address; no discovery."""
