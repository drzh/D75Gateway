#!/usr/bin/env python3
"""Run all legacy self-tests without distributing real speech or using a radio."""
import ast
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TOKENS = list('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789') + [
    'linked', 'linking', 'notlinked', 'isbusy', 'alpha', 'bravo', 'charlie', 'delta']


def write_synthetic_bank(directory, language, salt):
    # Dummy frame bytes for protocol tests only; do not play them on a radio.
    raw = bytearray(b'AMBE')
    lines = []
    offset = 0
    for i, token in enumerate(TOKENS):
        count = 2 + i % 3
        for j in range(count):
            raw.extend(bytes([(salt + i + j) % 256]) * 9)
        lines.append('{} {} {}'.format(token, offset, count))
        offset += count
    (directory / (language + '.ambe')).write_bytes(raw)
    (directory / (language + '.indx')).write_text('\n'.join(lines) + '\n', encoding='ascii')


def main():
    # On a newer interpreter, also check syntax against the Python 3.7 grammar.
    if sys.version_info >= (3, 8):
        for file in list((ROOT / 'd75gateway').rglob('*.py')) + list(ROOT.glob('*.py')) + list((ROOT / 'tests').glob('*.py')):
            ast.parse(file.read_text(encoding='utf-8'), filename=str(file), feature_version=(3, 7))
        print('PASS: Python 3.7 grammar compatibility', flush=True)
    with tempfile.TemporaryDirectory(prefix='d75-synthetic-') as directory:
        path = Path(directory)
        write_synthetic_bank(path, 'en_US', 1)
        write_synthetic_bank(path, 'en_GB', 97)
        for language in ('en_US', 'en_GB'):
            print('\n=== Synthetic fixture: {} ==='.format(language), flush=True)
            subprocess.run([sys.executable, '-m', 'd75gateway', '--callsign', 'N0CALL',
                            '--audio-dir', directory, '--language', language, '--self-test'],
                           cwd=str(ROOT), check=True)
        subprocess.run([sys.executable, '-m', 'd75gateway.voice_builder', '--self-test'],
                       cwd=str(ROOT), check=True)
    subprocess.run([sys.executable, '-m', 'unittest', 'tests.voice_preview', 'tests.resources', 'tests.v080', 'tests.v080rc2', 'tests.windows_native', 'tests.v081', 'tests.v082', 'tests.v083', 'tests.v084', 'tests.v085', 'tests.v086', 'tests.v087', 'tests.v088', 'tests.v089', 'tests.v090', 'tests.v091'], cwd=str(ROOT), check=True)
    print('\nAll offline regression groups passed. No physical radio, public reflector or real TTS used.')


if __name__ == '__main__':
    main()
