"""Collect GUI runtime notices from the Windows build environment."""
from pathlib import Path
import importlib.metadata as metadata
import shutil
import sys

out = Path('dist') / 'third-party-notices'
out.mkdir(exist_ok=True)
for package in ('pystray', 'Pillow', 'six'):
    dist = metadata.distribution(package)
    files = [f for f in dist.files or [] if any(term in str(f).lower() for term in ('license', 'copying', 'notice'))]
    found = []
    for i, file in enumerate(files):
        source = dist.locate_file(file)
        if source.is_file():
            dest = out / ('{}-{}-{}'.format(package, i, Path(file).name))
            shutil.copyfile(str(source), str(dest)); found.append(dest)
    if not found:
        # Preserve metadata even if the upstream wheel did not include a notice.
        (out / (package + '-METADATA.txt')).write_text(dist.read_text('METADATA') or '', encoding='utf-8')
        print('Review missing license text for ' + package, file=sys.stderr)
# Tcl/Tk distributions ship their own license. Copy it from the Python tree.
for directory in (Path(sys.base_prefix) / 'tcl', Path(sys.base_prefix) / 'Lib' / 'tkinter'):
    if directory.exists():
        for i, source in enumerate(p for p in directory.rglob('*') if p.is_file() and 'license' in p.name.lower()):
            shutil.copyfile(str(source), str(out / ('TclTk-{}-{}-{}'.format(directory.name, i, source.name))))
