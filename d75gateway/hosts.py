"""Exact-name reflector host loading and protocol selection."""

from pathlib import Path
import re

REF_RE = re.compile(r'REF[0-9]{3}[A-Z]')


def load_hosts(directory):
    path = Path(directory) / 'dplus.txt'
    hosts = {}
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
        parts = line.split('#', 1)[0].split()
        if len(parts) >= 2 and re.fullmatch(r'REF[0-9]{3}', parts[0].upper()):
            hosts[parts[0].upper()] = parts[1]
    if not hosts:
        raise ValueError('No REF entries in {}'.format(path))
    return hosts


ALL_RE = re.compile(r'(REF|XRF|DCS|XLX)[0-9]{3}[A-Z]')


PORTS = {'dplus': 20001, 'dextra': 30001, 'dcs': 30051}


def load_multi_hosts(directory, xlx_protocol='auto'):
    """Exact-name resolution; never guess XLX addresses from DCS/XRF numbers."""
    directory = Path(directory)
    tables = {}
    for proto, prefix in (('dplus', 'REF'), ('dextra', 'XRF'), ('dcs', 'DCS')):
        table = tables[proto] = {}
        for path in (directory / (proto + '.txt'), directory / (proto + '.local.txt')):
            if not path.is_file():
                continue
            for line in path.read_text(encoding='utf-8-sig', errors='replace').splitlines():
                parts = line.split('#', 1)[0].split()
                if len(parts) < 2:
                    continue
                name = parts[0].upper()
                if re.fullmatch(prefix + r'[0-9]{3}', name) or (
                        proto != 'dplus' and re.fullmatch(r'XLX[0-9]{3}', name)):
                    table[name] = parts[1]
    entries = {}
    for proto, table in tables.items():
        for name, address in table.items():
            if not name.startswith('XLX'):
                entries[name] = (proto, address, PORTS[proto])
    for name in set(tables['dcs']) | set(tables['dextra']):
        if not name.startswith('XLX'):
            continue
        if xlx_protocol == 'auto':
            proto = 'dcs' if name in tables['dcs'] else 'dextra'
        else:
            proto = xlx_protocol
        address = tables[proto].get(name) or tables['dcs'].get(name) or tables['dextra'].get(name)
        entries[name] = (proto, address, PORTS[proto])
    from d75gateway.host_overrides import read
    for name, item in read(directory).items():
        proto = item['protocol']
        entries[name] = (proto, item['address'], PORTS[proto])
    if not entries:
        raise ValueError('No supported reflector entries in ' + str(directory))
    return entries
