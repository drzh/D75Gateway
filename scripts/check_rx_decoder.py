"""Offline ABI/PCM smoke test of an explicitly supplied local decoder library."""
import argparse
from pathlib import Path
import struct
import time
from d75gateway.rx_audio import Decoder, load_decoder
from d75gateway.resource_setup import BUNDLED_DIR


def check(path, bank=None):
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
    # A library returning only zeros is not sufficient for a speech smoke test.
    if not peak:
        raise ValueError('Decoder returned only silent PCM for this voice bank')
    Decoder(lib).decode(frames[0])
    return dict(frames=len(frames), peak=peak, mean_decode_ms=1000*elapsed/len(frames))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library', type=Path)
    parser.add_argument('--bank', type=Path)
    args = parser.parse_args()
    print(check(args.library, args.bank))
    print('ABI smoke test only; listen and measure latency on real RX before release.')
