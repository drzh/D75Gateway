"""MMDVM frame parsing, D-STAR header CRC, and radio timing constants."""

import re

SILENCE = bytes.fromhex("9e 8d 32 88 26 1a 3f 61 e8")


SYNC = bytes.fromhex("55 2d 16")


NULL_SLOW = bytes.fromhex("16 29 f5")


def crc16(data):
    crc = 0xffff
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0x8408 if crc & 1 else 0)
    return (crc ^ 0xffff).to_bytes(2, "little")


def frame(command, payload=b""):
    if len(payload) > 252:
        raise ValueError("Payload too long")
    return bytes((0xe0, len(payload) + 3, command)) + payload


def make_header(callsign, local_module="C"):
    if not re.fullmatch(r"[A-Z0-9]{1,7}", callsign):
        raise ValueError("Callsign must contain 1-7 uppercase letters/digits")
    if not re.fullmatch(r"[A-Z]", local_module):
        raise ValueError("Local module must be A-Z")
    base = callsign.ljust(7)
    # Match the successful captured Echo playback: RPT2, RPT1, YOUR, MY, MY2.
    body = b"\x00" * 3 + (
        base + "G" + base + local_module + "CQCQCQ  " +
        callsign.ljust(8) + "    "
    ).encode("ascii")
    return frame(0x10, body + crc16(body))


def validate(frames):
    if len(frames) < 3 or frames[0][:3] != b"\xe0\x2c\x10":
        raise ValueError("Invalid initial header")
    if len(frames[0]) != 44 or crc16(frames[0][3:-2]) != frames[0][-2:]:
        raise ValueError("Header CRC/length mismatch")
    if frames[-1] != b"\xe0\x03\x13":
        raise ValueError("Missing EOT")
    for i, f in enumerate(frames[1:-1]):
        if len(f) != 15 or f[:3] != b"\xe0\x0f\x11":
            raise ValueError("Invalid voice frame")
        if f[-3:] != (SYNC if i % 21 == 0 else NULL_SLOW):
            raise ValueError("Invalid slow-data synchronization")


EOT = frame(0x13)


LOST = 0x12


HEADER_GAP = 0.050


VOICE_INTERVAL = 0.020


class FrameParser:
    def __init__(self):
        self.buffer = bytearray()

    def feed(self, chunk):
        self.buffer.extend(chunk)
        result = []
        while self.buffer:
            if self.buffer[0] != 0xe0:
                del self.buffer[0]
                continue
            if len(self.buffer) < 2:
                break
            size = self.buffer[1]
            if size < 3:
                del self.buffer[0]
                continue
            if len(self.buffer) < size:
                break
            result.append(bytes(self.buffer[:size]))
            del self.buffer[:size]
        return result
