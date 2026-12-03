"""Native Windows entry point; graphical launcher by default, CLI preserved."""
import json
import os
import re
import secrets
import socket
import sys

from d75gateway import __version__
from d75gateway import cli, host_update, resource_setup, voice_preview
from d75gateway.hosts import ALL_RE
from d75gateway.mmdvm import make_header
from d75gateway.platform_io import IS_WINDOWS, radio_lock, require_rfcomm
from d75gateway.web.control import web_atomic_json
from d75gateway.web.server import load_web_token

MAC = re.compile(r'(?:[0-9A-F]{2}:){5}[0-9A-F]{2}')


def validate_config(config):
    if not isinstance(config, dict):
        raise ValueError('Invalid launcher configuration')
    if set(config) != {'callsign', 'address', 'reflector', 'enable_tx'}:
        from d75gateway.config import validate
        return validate(config)
    if not all(isinstance(config[k], str) for k in ('callsign', 'address', 'reflector')):
        raise ValueError('Invalid configuration text')
    callsign = config['callsign'].strip().upper()
    address = config['address'].strip().upper().replace('-', ':')
    reflector = config['reflector'].strip().upper()
    make_header(callsign)
    if not MAC.fullmatch(address):
        raise ValueError('Bluetooth address must be six colon-separated hex bytes')
    if reflector and not ALL_RE.fullmatch(reflector):
        raise ValueError('Invalid startup reflector; use REF/XRF/DCS/XLXnnnM')
    if type(config['enable_tx']) is not bool:
        raise ValueError('Invalid transmit permission')
    return dict(callsign=callsign, address=address, reflector=reflector, enable_tx=config['enable_tx'])


def load_config(path):
    try:
        with path.open(encoding='utf-8') as stream:
            raw = stream.read(4097)
        if len(raw) > 4096:
            raise ValueError('Configuration exceeds size limit')
        return validate_config(json.loads(raw))
    except FileNotFoundError:
        return None


def prompt_config(previous=None, input_fn=input):
    previous = previous or {}
    def field(label, key, optional=False):
        old = previous.get(key, '')
        suffix = ' [{}]'.format(old) if old else (' [optional]' if optional else '')
        value = input_fn(label + suffix + ': ').strip()
        if value == '-' and optional:
            return ''
        return value or old
    cfg = dict(callsign=field('Your amateur radio callsign', 'callsign'),
               address=field('TH-D75 Bluetooth MAC address', 'address'),
               reflector=field('Startup reflector ("-" for none)', 'reflector', True),
               enable_tx=input_fn('Enable network transmission? [y/N]: ').strip().lower() in ('y', 'yes'))
    return validate_config(cfg)


def create_token(path):
    # The default directory is inside the Windows user profile. Do not grant
    # permissions or change ACLs on files supplied by the operator.
    try:
        fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, 'w', encoding='ascii') as stream:
            stream.write(secrets.token_urlsafe(32) + '\n')
    except FileExistsError:
        pass
    return load_web_token(path)


def gateway_args(data, cfg):
    if 'auto_connect' in cfg:
        from d75gateway.config import arguments
        return arguments(data, cfg)
    args = ['--callsign', cfg['callsign'], '--address', cfg['address'],
            '--data-dir', str(data), '--allow-no-audio', '--network', '--run',
            '--web', '--web-bind', '127.0.0.1', '--web-port', '8765',
            '--web-token-file', str(data / 'web.token'),
            '--web-settings-file', str(data / 'web.json'),
            '--state-file', str(data / 'state.json')]
    if cfg['reflector']:
        args += ['--reflector', cfg['reflector']]
    if cfg['enable_tx']:
        args.append('--enable-tx')
    return args


def dispatch(main, args):
    previous = sys.argv[:]
    try:
        sys.argv[:] = [previous[0]] + list(args)
        return main()
    finally:
        sys.argv[:] = previous


def bluetooth_test(address=None):
    require_rfcomm()
    if address:
        address = address.upper().replace('-', ':')
        if not MAC.fullmatch(address):
            raise ValueError('Invalid Bluetooth MAC address')
        with radio_lock(address):
            with socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM) as radio:
                radio.settimeout(12)
                radio.connect((address, 2))
        print('RFCOMM channel 2 connected and closed; no voice or network packets sent.')
    else:
        with socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM):
            print('Bluetooth Classic RFCOMM socket opened. A radio connection is not yet verified.')


def interactive(setup=False):
    if not IS_WINDOWS:
        raise RuntimeError('The interactive launcher is intended for native Windows; use python -m d75gateway on Linux')
    data = resource_setup.DEFAULT_DATA_DIR
    for name in ('audio', 'hosts'):
        (data / name).mkdir(parents=True, exist_ok=True)
    path = data / 'config.local.json'
    cfg = load_config(path)
    if cfg is None or setup:
        cfg = dict(cfg or {}, **prompt_config(cfg))
        web_atomic_json(path, cfg)
    token = create_token(data / 'web.token')
    print('\nD75Gateway {} (native Windows preview)'.format(__version__), flush=True)
    print('Data folder: {}'.format(data), flush=True)
    print('Dashboard: http://127.0.0.1:8765', flush=True)
    print('Private dashboard access token: {}'.format(token), flush=True)
    print('Press Ctrl+C for a graceful shutdown. Pair the TH-D75 in Windows and select Bluetooth Reflector Terminal Mode.', flush=True)
    print('Network TX: {}'.format('enabled' if cfg['enable_tx'] else 'listen-only'), flush=True)
    return dispatch(cli.main, gateway_args(data, cfg))


def main():
    args = sys.argv[1:]
    interactive_run = args in (['--console'], ['--console-setup'])
    try:
        if not args or args in (['--setup'], ['--minimized']):
            if not IS_WINDOWS:
                raise RuntimeError('Use python -m d75gateway --web-ui on Linux')
            from d75gateway.launcher.windows_gui import run_gui
            code = run_gui(setup=args == ['--setup'], minimized=args == ['--minimized'])
            if code:
                raise SystemExit(code)
            return
        if interactive_run:
            return interactive(args == ['--console-setup'])
        if args == ['--gui-check']:
            import tkinter as tk
            import PIL
            import pystray
            print('Tk/Tcl version: ' + str(tk.Tcl().eval('info patchlevel')))
            print('Bundled Windows tray dependencies available')
            from d75gateway.bluetooth_devices import paired_devices
            from d75gateway.monitoring import windows_values
            # CI machines need not have a Bluetooth adapter. Check ABI and DLL
            # availability while treating a genuine device query error as diagnostic.
            try:
                print('Paired Classic devices: {}'.format(len(paired_devices())))
            except OSError as exc:
                print('Bluetooth device query unavailable: {}'.format(exc))
            cpu, sample = windows_values()
            if cpu is None or 'process_memory' not in sample or 'memory_total' not in sample:
                raise RuntimeError('Windows monitoring APIs unavailable')
            print('Windows monitoring APIs available')
            return
        if args == ['--version']:
            print(__version__)
            return
        if args[0] == '--bluetooth-check':
            if len(args) > 2:
                raise ValueError('Usage: D75Gateway.exe --bluetooth-check [MAC]')
            return bluetooth_test(args[1] if len(args) == 2 else None)
        tools = {'--resources': resource_setup.main, '--hosts': host_update.main,
                 '--voice-preview': voice_preview.main}
        if args[0] in tools:
            return dispatch(tools[args[0]], args[1:])
        return cli.main()
    except (OSError, ValueError, RuntimeError, EOFError) as exc:
        print('ERROR: {}'.format(exc), file=sys.stderr)
        if interactive_run:
            try:
                input('Press Enter to close this window...')
            except EOFError:
                pass
        raise SystemExit(1)
    except SystemExit as exc:
        if interactive_run and exc.code:
            try:
                input('Press Enter to close this window...')
            except EOFError:
                pass
        raise


if __name__ == '__main__':
    main()
