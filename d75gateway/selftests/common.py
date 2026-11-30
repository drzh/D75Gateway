"""Shared regression test packet helpers."""

from d75gateway.mmdvm import crc16, frame


def test_header(callsign, urcall):
    body = b'\x00'*3 + ('DIRECT  DIRECT  ' + urcall +
                        callsign.ljust(8) + '    ').encode('ascii')
    return frame(0x10, body + crc16(body))
