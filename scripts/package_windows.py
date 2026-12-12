"""Package the verified Windows artifact with a single clean top-level folder."""
from pathlib import Path
import sys
import zipfile

source, output = map(Path, sys.argv[1:])
for name in ('D75Gateway.exe', 'D75Gateway-CLI.exe', 'README-Windows.md', 'README-Windows.en.md', 'docs/android.md', 'docs/android.en.md', 'SHA256SUMS.txt'):
    if not (source / name).is_file():
        raise SystemExit('Missing artifact file: ' + name)
with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
    for path in sorted(source.rglob('*')):
        if path.is_file():
            archive.write(path, 'D75Gateway-Windows-x64/' + path.relative_to(source).as_posix())
