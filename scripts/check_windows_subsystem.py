"""Assert actual PE subsystem fields, not merely PyInstaller flags."""
import struct
import sys
from pathlib import Path


def subsystem(path):
    with Path(path).open('rb') as f:
        if f.read(2) != b'MZ':
            raise ValueError('Not a Windows executable')
        f.seek(0x3c)
        pe, = struct.unpack('<I', f.read(4))
        f.seek(pe)
        if f.read(4) != b'PE\0\0':
            raise ValueError('Invalid PE signature')
        f.seek(pe + 24 + 68)
        return struct.unpack('<H', f.read(2))[0]


if __name__ == '__main__':
    assert subsystem(sys.argv[1]) == 2, 'GUI executable is not Windows subsystem'
    assert subsystem(sys.argv[2]) == 3, 'CLI executable is not console subsystem'
    print('PASS: distinct GUI and console PE subsystems')
