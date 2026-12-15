"""D75Gateway v0.8: resilient D-STAR gateway with optional bilingual web management.
Python 3.7+ on Linux; experimental native Windows support; no runtime third-party dependencies. Supports local Echo,
Info, unlink, reconnect and DPlus/DExtra/DCS RX/TX; XLX via DCS or DExtra.
Network mode is opt-in with --network; network TX is separately opt-in.
Optional persistent link intent and background DNS; never remounts filesystems
or alters system services itself."""

from pathlib import Path
import argparse
import logging
import re
import subprocess
import sys

from d75gateway.audio import VoiceBank
from d75gateway.hosts import ALL_RE
from d75gateway.host_update import normalize_sources
from d75gateway.mmdvm import make_header
from d75gateway.runner import run_radio, run_ref
from d75gateway.resource_setup import DEFAULT_DATA_DIR, seed_defaults
from d75gateway.platform_io import IS_WINDOWS
from d75gateway.selftests.local import self_test
from d75gateway.selftests.multi import multi_self_test
from d75gateway.selftests.recovery import recovery_self_test
from d75gateway.selftests.ref import ref_self_test
from d75gateway.selftests.web import web_self_test
from d75gateway.web.control import UI_LANGS


def main(argv=None, managed=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if managed is None and argv == ["--version"]:
        from d75gateway import __version__
        print(__version__)
        return 0
    if managed is None and argv[:1] == ["--decoder"]:
        from d75gateway.decoder_config import main as decoder_main
        return decoder_main(argv[1:])
    if managed is None and "--demo" in argv:
        from d75gateway.demo import main as demo_main
        return demo_main(argv)
    if managed is None and argv[:1] == ['--web-ui']:
        from d75gateway.managed_app import headless
        return headless(argv[1:])
    parser = argparse.ArgumentParser(description=__doc__, epilog="Use --demo for an isolated offline Dashboard or --web-ui as the first argument for managed Web setup without a radio connection.")
    parser.add_argument('--callsign', required=True)
    parser.add_argument('--address', help='Bluetooth MAC address')
    parser.add_argument('--data-dir', type=Path, default=DEFAULT_DATA_DIR, help='Private runtime assets directory (default: package resources/ on Linux, LOCALAPPDATA/D75Gateway on Windows)')
    parser.add_argument('--audio-dir', help='Override English AMBE directory; default DATA_DIR/audio')
    parser.add_argument('--language', choices=('en_US', 'en_GB'), default='en_US')
    parser.add_argument('--local-module', default='C')
    parser.add_argument('--max-echo-seconds', type=int, default=30)
    parser.add_argument('--no-startup-announcement', action='store_true')
    parser.add_argument('--allow-no-audio', action='store_true',
                        help='Run without local speech if the selected voice pair is missing (Echo and DV still work)')
    parser.add_argument('--demo-links', action='store_true',
                        help='Simulate links locally (no network; announcements are fictional)')
    parser.add_argument('--network', action='store_true', help='Enable real multi-reflector network mode')
    parser.add_argument('--xlx-protocol', choices=('auto','dcs','dextra'), default='auto', help='XLX transport; auto prefers DCS host entries')
    parser.add_argument('--reflector', type=str.upper, help='Startup target, e.g. REF030C')
    parser.add_argument('--state-file', help='Optional persistent JSON link state; parent must already exist')
    parser.add_argument('--force-reflector', action='store_true', help='Override saved link intent with --reflector and save the new intent')
    parser.add_argument('--hosts-dir', help='Override host directory; default DATA_DIR/hosts')
    parser.add_argument('--hosts-update-hours', type=float, default=None,
                        help='Periodic refresh hours (default 24 for internal hosts, 0 for external); 0 disables periodic refresh')
    parser.add_argument('--hosts-source', action='append', help='HTTPS base URL; repeat for fallback order (replaces defaults)')
    parser.add_argument('--hosts-offline', action='store_true', help='Never fetch hosts automatically or through dashboard')
    parser.add_argument('--enable-tx', action='store_true', help='Allow CQ transmission after OKRW or legacy ACK; default listen-only')
    parser.add_argument('--web', action='store_true', help='Enable authenticated bilingual web dashboard (network run only)')
    parser.add_argument('--web-bind', default='127.0.0.1', help='Web listening IPv4 address; default loopback')
    parser.add_argument('--web-port', type=int, default=8765)
    parser.add_argument('--web-token-file', help='Private access token file (chmod 600 on Linux; user-profile ACL on Windows)')
    parser.add_argument('--web-settings-file', help='Dashboard settings file (default DATA_DIR/web.json)' )
    parser.add_argument('--web-language', choices=UI_LANGS, default='zh_CN')
    parser.add_argument('--history-file', type=Path, help='SQLite history path (default DATA_DIR/history.sqlite3)')
    parser.add_argument('--history-days', type=int, default=90, help='Retain history for N days; 0 keeps all records')
    parser.add_argument('--no-history', action='store_true', help='Disable persistent QSO and link history')
    parser.add_argument('--voice-dir', help='Additional optional AMBE voice pack directory; default DATA_DIR/audio')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--self-test', action='store_true')
    mode.add_argument('--run', action='store_true')
    args = parser.parse_args(argv)
    args.managed = managed
    args.radio_transport = getattr(managed, 'radio_transport', None)
    default_audio = args.audio_dir is None
    args.audio_dir = args.audio_dir or str(args.data_dir / 'audio')
    external_hosts = args.external_hosts = args.hosts_dir is not None
    try:
        args.hosts_source = normalize_sources(args.hosts_source)
    except ValueError as exc:
        parser.error(str(exc))
    if args.hosts_update_hours is None:
        args.hosts_update_hours = 0 if external_hosts else 24
    if not (args.hosts_update_hours == 0 or 1 <= args.hosts_update_hours <= 720):
        parser.error('--hosts-update-hours must be 0 or 1-720')
    args.host_updates_enabled = not args.hosts_offline and (not external_hosts or args.hosts_update_hours > 0)
    args.hosts_dir = args.hosts_dir or str(args.data_dir / 'hosts')
    args.voice_dir = args.voice_dir or str(args.data_dir / 'audio')
    args.callsign, args.local_module = args.callsign.upper(), args.local_module.upper()
    if not 1 <= args.max_echo_seconds <= 120:
        parser.error('--max-echo-seconds must be between 1 and 120')
    if args.run and (not args.address or not re.fullmatch(
            r'(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}', args.address)):
        parser.error('--run requires a valid --address')
    if args.reflector and (not args.network or not ALL_RE.fullmatch(args.reflector)):
        parser.error('--reflector requires --network and REF/XRF/DCS/XLXnnnM')
    if (args.state_file or args.force_reflector) and not args.network:
        parser.error('--state-file and --force-reflector require --network')
    if args.force_reflector and not (args.state_file and args.reflector):
        parser.error('--force-reflector requires --state-file and --reflector')
    if args.network and args.demo_links:
        parser.error('Cannot combine real network mode and simulated links')
    if args.web and not (args.run and args.network and args.web_token_file):
        parser.error('--web requires --run, --network and --web-token-file')
    if args.web and IS_WINDOWS and args.web_bind != '127.0.0.1':
        parser.error('Native Windows dashboard is loopback-only in this preview; use 127.0.0.1')
    if not 1 <= args.web_port <= 65535:
        parser.error('--web-port must be 1-65535')
    if not 0 <= args.history_days <= 3650:
        parser.error('--history-days must be 0-3650')
    if not args.history_file:
        args.history_file = args.data_dir / 'history.sqlite3'
    if args.web and not args.web_settings_file:
        args.web_settings_file = str(args.data_dir / 'web.json')
    paths = [str(Path(x).resolve()) for x in (args.state_file, args.web_settings_file, args.web_token_file, args.history_file) if x]
    if len(paths) != len(set(paths)):
        parser.error('State, web settings, token and history paths must be distinct')
    if args.enable_tx and not args.network:
        parser.error('--enable-tx requires --network')
    logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
    try:
        make_header(args.callsign, args.local_module)
        if default_audio or (args.run and args.network and not external_hosts):
            for path in seed_defaults(args.data_dir, audio=default_audio,
                                      hosts=args.run and args.network and not external_hosts):
                logging.info('Installed bundled default: %s', path)
        if args.run:
            args.data_dir.mkdir(parents=True, exist_ok=True)
            if args.audio_dir == str(args.data_dir / 'audio'):
                Path(args.audio_dir).mkdir(parents=True, exist_ok=True)
        try:
            bank = VoiceBank(args.audio_dir, args.language)
        except FileNotFoundError:
            if not args.run or not args.allow_no_audio:
                raise
            bank = None
            logging.warning('Selected voice bank is missing; no local speech unless another installed bank is available in the dashboard')
        if args.self_test:
            self_test(bank, args.callsign, args.local_module)
            ref_self_test(bank, args.callsign, args.local_module)
            multi_self_test(bank, args.callsign, args.local_module)
            recovery_self_test(bank, args.callsign, args.local_module)
            web_self_test(bank, args.callsign, args.local_module, args.audio_dir, args.language)
        elif args.network:
            run_ref(args, bank)
        else:
            if args.demo_links:
                logging.warning('DEMO MODE: all reflector link announcements are simulated!')
            run_radio(args, bank)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        if managed:
            raise
        parser.exit(1, 'ERROR: {}\n'.format(exc))
