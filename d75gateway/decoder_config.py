"""Explicit, per-user receive decoder selection. Never fetch or search arbitrary libraries."""
import argparse
import json
import os
from pathlib import Path

from d75gateway.web.control import web_atomic_json

FILENAME = 'decoder.local.json'


def validate_path(value, exists=False):
    if not isinstance(value, str) or not value or len(value) > 4096 or '\x00' in value:
        raise ValueError('Invalid decoder library path')
    path = Path(value)
    if not path.is_absolute():
        raise ValueError('Decoder library path must be absolute')
    if exists and not path.is_file():
        raise ValueError('Decoder library file does not exist')
    return path


def selected(data, environ=None):
    """Explicit environment override wins, including invalid paths (no fallback)."""
    env = os.environ if environ is None else environ
    if env.get('D75_RX_DECODER'):
        return validate_path(env['D75_RX_DECODER']), 'environment'
    if data is None:
        return None, 'none'
    try:
        with (Path(data)/FILENAME).open(encoding='utf-8') as stream:
            raw = stream.read(8193)
        if len(raw) > 8192:
            raise ValueError('Decoder preference too large')
        cfg = json.loads(raw)
        if not isinstance(cfg, dict) or set(cfg) != {'library'}:
            raise ValueError('Invalid decoder preference')
        return validate_path(cfg['library']), 'saved'
    except FileNotFoundError:
        return None, 'none'


def save(data, library):
    path = validate_path(str(library), exists=True).resolve(strict=True)
    data = Path(data)
    data.mkdir(parents=True, exist_ok=True)
    web_atomic_json(data/FILENAME, {'library': str(path)})
    return path


def clear(data):
    try:
        (Path(data)/FILENAME).unlink()
    except FileNotFoundError:
        pass


def smoke_check(path, bank=None):
    """ABI/PCM smoke check; no playback, recording, RF or network."""
    import struct
    import time
    from d75gateway.rx_audio import Decoder, load_decoder
    from d75gateway.resource_setup import BUNDLED_DIR
    raw = Path(bank or BUNDLED_DIR/'audio/en_US.ambe').read_bytes()
    if raw[:4] != b'AMBE' or (len(raw)-4) % 9 or len(raw) < 13:
        raise ValueError('Invalid AMBE bank')
    frames = [raw[i:i+9] for i in range(4, min(len(raw), 4+9*250), 9)]
    lib = load_decoder(Path(path).resolve(strict=True))
    decoder = Decoder(lib)
    peak = 0
    before = time.perf_counter()
    for frame in frames:
        pcm = decoder.decode(frame)
        peak = max(peak, max(abs(sample) for sample in struct.unpack('<160h', pcm)))
    elapsed = time.perf_counter()-before
    if not peak:
        raise ValueError('Decoder returned only silent PCM for this voice bank')
    Decoder(lib).decode(frames[0])
    return dict(frames=len(frames), peak=peak, mean_decode_ms=1000*elapsed/len(frames))


def main(argv):
    from d75gateway.resource_setup import DEFAULT_DATA_DIR
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('status','set','clear','check'))
    parser.add_argument('library', nargs='?')
    parser.add_argument('--data-dir', type=Path, default=(DEFAULT_DATA_DIR if os.name == 'nt' else Path.home()/'.local/share/d75gateway'))
    args = parser.parse_args(argv)
    try:
        if args.action == 'set':
            if not args.library:
                parser.error('Specify an approved absolute library path')
            path = save(args.data_dir, args.library)
            print('Saved approved decoder:', path)
        elif args.action == 'clear':
            clear(args.data_dir)
        elif args.action == 'check':
            path = validate_path(args.library, exists=True) if args.library else selected(args.data_dir)[0]
            if path is None:
                raise ValueError('No decoder selected')
            print(smoke_check(path))
            print('ABI smoke test only; real RX listening must be verified separately.')
            return
        elif args.library:
            parser.error('Unexpected library argument')
        path, source = selected(args.data_dir)
        print('Selection: {} ({})'.format(path or 'none', source))
        if path is not None and not path.is_file():
            print('WARNING: library file missing')
        print('Restart the gateway worker to apply changes. Environment overrides saved selection.')
    except (ValueError, OSError, AttributeError) as exc:
        parser.exit(1, 'Decoder error: {}\n'.format(exc))
