"""Explicit per-name overrides, separate from downloaded and bundled tables."""
import ipaddress
import json
import os
from pathlib import Path
import re
import tempfile
from d75gateway.platform_io import sync_parent, exclusive_file_lock

FILENAME = 'overrides.json'
MAX_RECORDS = 500
PORTS = {'dplus': 20001, 'dextra': 30001, 'dcs': 30051}
PROTOCOLS = {'REF': ('dplus',), 'XRF': ('dextra',), 'DCS': ('dcs',), 'XLX': ('dcs', 'dextra')}


def valid_address(address):
    if not isinstance(address, str) or len(address) > 253 or not address:
        return False
    try:
        return ipaddress.ip_address(address).version == 4
    except ValueError:
        return (not all(c.isdigit() or c == '.' for c in address) and all(
            re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?', label)
            for label in address.rstrip('.').split('.')))


def validate(records):
    if not isinstance(records, dict) or len(records) > MAX_RECORDS:
        raise ValueError('At most 500 explicit host overrides')
    result = {}
    for name, item in records.items():
        if not isinstance(name, str) or not re.fullmatch(r'(REF|XRF|DCS|XLX)[0-9]{3}', name):
            raise ValueError('Use a six-character reflector name without module')
        if not isinstance(item, dict) or set(item) != {'protocol','address'}:
            raise ValueError('Invalid host override fields')
        if item['protocol'] not in PROTOCOLS[name[:3]] or not valid_address(item['address']):
            raise ValueError('Invalid host address or transport for ' + name)
        result[name] = dict(item)
    return result


def read(directory):
    path = Path(directory) / FILENAME
    try:
        with path.open(encoding='utf-8') as f:
            raw = f.read(262145)
        if len(raw) > 262144:
            raise ValueError('Host overrides file is too large')
        return validate(json.loads(raw))
    except FileNotFoundError:
        return {}


def validate_edit(data):
    if not isinstance(data, dict):
        raise ValueError('Invalid host edit')
    action = data.get('action')
    if action == 'host_set' and set(data) == {'action','name','protocol','address'}:
        validate({data['name']: {'protocol':data['protocol'], 'address':data['address']}})
    elif action == 'host_delete' and set(data) == {'action','name'}:
        if not isinstance(data['name'], str) or not re.fullmatch(r'(REF|XRF|DCS|XLX)[0-9]{3}', data['name']):
            raise ValueError('Invalid host name')
    elif action == 'host_import' and set(data) == {'action','records'}:
        validate(data['records'])
    else:
        raise ValueError('Invalid host edit fields')


def edit(directory, data):
    validate_edit(data)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    with exclusive_file_lock(directory / '.update.lock'):
        records = read(directory)
        if data['action'] == 'host_set':
            records[data['name']] = dict(protocol=data['protocol'], address=data['address'])
        elif data['action'] == 'host_delete':
            if data['name'] not in records:
                raise ValueError('Only explicit overrides can be deleted')
            del records[data['name']]
        else:
            records.update(data['records'])  # merge, never erase unrelated records
        records = validate(records)
        path = directory / FILENAME
        temp = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=str(directory), delete=False) as f:
                temp = f.name
                json.dump(records, f, indent=2, sort_keys=True)
                f.write('\n'); f.flush(); os.fsync(f.fileno())
            os.replace(temp, str(path)); temp = None
            sync_parent(path)
        finally:
            if temp:
                os.unlink(temp)
    return records
