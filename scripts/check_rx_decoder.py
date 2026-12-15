"""Offline ABI/PCM smoke test of an explicitly supplied local decoder library."""
import argparse
from pathlib import Path
from d75gateway.decoder_config import smoke_check as check


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library', type=Path)
    parser.add_argument('--bank', type=Path)
    args = parser.parse_args()
    print(check(args.library, args.bank))
    print('ABI smoke test only; listen and measure latency on real RX before release.')
