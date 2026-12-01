"""Validated private launcher configuration. Never expose credentials."""
from pathlib import Path
import json
import re
from d75gateway.hosts import ALL_RE
from d75gateway.mmdvm import make_header
from d75gateway.web.control import web_atomic_json

MAC = re.compile(r'(?:[0-9A-F]{2}:){5}[0-9A-F]{2}')
BASE = dict(callsign='', address='', reflector='', enable_tx=False)
OPTIONS = dict(auto_connect=True, restore_link=True, hosts_hours=24, hosts_offline=False,
               history_days=90, history_enabled=True)


def validate(data):
    if not isinstance(data, dict) or set(data) - set(BASE) - set(OPTIONS) or set(BASE) - set(data):
        raise ValueError('Invalid configuration fields')
    cfg = dict(OPTIONS, **data)
    for name in ('callsign', 'address', 'reflector'):
        if not isinstance(cfg[name], str):
            raise ValueError('Invalid ' + name)
        cfg[name] = cfg[name].strip().upper()
    cfg['address'] = cfg['address'].replace('-', ':')
    make_header(cfg['callsign'])
    if not MAC.fullmatch(cfg['address']):
        raise ValueError('Use six colon-separated Bluetooth hex bytes')
    if cfg['reflector'] and not ALL_RE.fullmatch(cfg['reflector']):
        raise ValueError('Use a reflector such as REF030C or XLX002A')
    for name in ('enable_tx', 'auto_connect', 'restore_link', 'hosts_offline', 'history_enabled'):
        if type(cfg[name]) is not bool:
            raise ValueError('Invalid boolean: ' + name)
    for name, maximum in (('hosts_hours', 720), ('history_days', 3650)):
        if type(cfg[name]) is not int or not 0 <= cfg[name] <= maximum:
            raise ValueError('Invalid ' + name)
    return cfg


def load(path):
    try:
        with Path(path).open(encoding='utf-8') as f:
            raw = f.read(16385)
        if len(raw) > 16384:
            raise ValueError('Configuration too large')
        return validate(json.loads(raw))
    except FileNotFoundError:
        return None


def save(path, data):
    cfg = validate(data)
    web_atomic_json(Path(path), cfg)
    return cfg


def arguments(data, cfg):
    """Explicit startup options, including the operator's TX authorization."""
    args = ['--callsign', cfg['callsign'], '--address', cfg['address'],
            '--data-dir', str(data), '--allow-no-audio', '--network', '--run',
            '--web', '--web-bind', '127.0.0.1', '--web-port', '8765',
            '--web-token-file', str(data / 'web.token'),
            '--web-settings-file', str(data / 'web.json'),
            '--hosts-update-hours', str(cfg['hosts_hours']),
            '--history-days', str(cfg['history_days'])]
    if cfg['restore_link']:
        args += ['--state-file', str(data / 'state.json')]
    if cfg['reflector']:
        args += ['--reflector', cfg['reflector']]
    if cfg['enable_tx']:
        args.append('--enable-tx')
    if cfg['hosts_offline']:
        args.append('--hosts-offline')
    if not cfg['history_enabled']:
        args.append('--no-history')
    return args
