"""DExtra/DCS wire codecs and XLX legacy transport identities."""

from d75gateway.hosts import ALL_RE
from d75gateway.mmdvm import SILENCE


def module_field(name):
    if not ALL_RE.fullmatch(name):
        raise ValueError('Invalid reflector: ' + name)
    return (name[:6] + ' ' + name[6]).encode('ascii')


def wire_target(target, protocol):
    # XLX exposes a DCS/XRF identity to legacy clients; keep the exact ID and module.
    if target.startswith('XLX'):
        return ('DCS' if protocol == 'dcs' else 'XRF') + target[3:]
    return target


def legacy_connect(callsign, local_module, target, protocol):
    base = callsign.ljust(8).encode('ascii') + (local_module + target[6]).encode('ascii')
    if protocol == 'dextra':
        return base + b'\x0b'  # revision 1 client
    # DCS 519-byte gateway format, with reflector base and plain identifying HTML.
    return (base + b'\0' + target[:6].ljust(8).encode('ascii') +
            b'<html>D75Gateway</html>'.ljust(500, b'\0'))


def legacy_disconnect(callsign, local_module, target, protocol):
    base = callsign.ljust(8).encode('ascii') + local_module.encode('ascii') + b' \0'
    if protocol == 'dcs':
        base += target[:6].ljust(8).encode('ascii')
    return base


def legacy_poll(callsign, local_module, target, protocol):
    if protocol == 'dextra':
        return callsign.ljust(8).encode('ascii') + b'\0'
    return (callsign.ljust(7) + local_module).encode('ascii') + b'\0' + module_field(target)


def dextra_packet(data):
    """Translate internally normalized DPlus packet into standard DExtra DSVT."""
    if len(data) in (58, 29):
        return data[2:]
    if len(data) == 32:
        return data[2:17] + bytes.fromhex('55 c8 7a 00 00 00 00 00 00 25 1a c6')
    raise ValueError('Invalid normalized DSVT length')


def dcs_packet(body, stream, seq, payload, count, end=False):
    if len(body) != 39 or len(payload) != 12 or not 0 < stream < 65536 or not 0 <= seq <= 20:
        raise ValueError('Invalid DCS frame arguments')
    if end:
        payload = SILENCE + b'\x55'*3
    return (b'0001' + body + stream.to_bytes(2, 'little') + bytes((seq | (0x40 if end else 0),)) +
            payload + (count % (1 << 24)).to_bytes(3, 'little') + b'\x01\x00\x21' + b' '*20 + b'\0'*16)
