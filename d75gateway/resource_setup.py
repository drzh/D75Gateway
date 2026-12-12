"""Install, copy and validate runtime assets without network or service changes."""
import argparse
import errno
import os
from pathlib import Path
import re
import shutil
import tempfile

from d75gateway.audio import VoiceBank, VOICE_LANGS, check_bank

DEFAULT_DATA_DIR = (Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local') / 'D75Gateway'
                    if os.name == 'nt' else Path(__file__).resolve().with_name('resources'))
BUNDLED_DIR = Path(__file__).resolve().with_name('resources') / 'defaults'
HOST_FILES = {'dplus.txt': ('DPlus_Hosts.txt', 'REF'),
              'dextra.txt': ('DExtra_Hosts.txt', 'XRF'),
              'dcs.txt': ('DCS_Hosts.txt', 'DCS')}
ENGLISH = ('en_US', 'en_GB')


def host_count(path, prefix):
    names = set()
    for line in Path(path).read_text(encoding='utf-8', errors='replace').splitlines():
        parts = line.split('#', 1)[0].split()
        if len(parts) < 2:
            continue
        name = parts[0].upper()
        if re.fullmatch(prefix + r'[0-9]{3}', name) or (
                prefix != 'REF' and re.fullmatch(r'XLX[0-9]{3}', name)):
            names.add(name)
    if not names:
        raise ValueError('No supported host records in {}'.format(path))
    return len(names)


def check_resources(data_dir):
    root = Path(data_dir)
    counts = {}
    for name, (_, prefix) in HOST_FILES.items():
        counts['hosts/' + name] = host_count(root / 'hosts' / name, prefix)
    for language in VOICE_LANGS:
        directory = root / 'audio'
        paths = [directory / (language + suffix) for suffix in ('.ambe', '.indx')]
        if language in ENGLISH or any(p.exists() for p in paths):
            bank = check_bank(VoiceBank(directory, language), language.startswith('zh_'))
            counts['audio/' + language] = bank.count
    return counts


# Android SELinux denies hard links even in application-private storage.
# Some other filesystems also do not implement hard links.
_LINK_UNAVAILABLE = {errno.EACCES, errno.EPERM, errno.ENOSYS}
_LINK_UNAVAILABLE.update(getattr(errno, name) for name in ('ENOTSUP', 'EOPNOTSUPP')
                         if hasattr(errno, name))


def _copy_exclusive(staged, target):
    """Copy staged bytes into a new file; never truncate an existing file.

    Used only when hard-link publication is unavailable. This fallback is
    not atomic for readers; the managed application's launcher lock and
    startup ordering keep it ahead of the radio worker and Web listener.
    Remove our incomplete output on a handled write failure.
    """
    with staged.open('rb') as inp:
        # Exclusive creation is essential: a separate exists() check followed
        # by replace() would allow a concurrent import to be overwritten.
        fd = os.open(str(target), os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                     getattr(os, 'O_BINARY', 0), 0o644)
        try:
            with os.fdopen(fd, 'wb') as out:
                shutil.copyfileobj(inp, out)
                out.flush()
                os.fsync(out.fileno())
        except BaseException:
            target.unlink()
            raise


def _copy_new(source, target):
    """Install a staged file without replacing existing data.

    Prefer atomic hard-link publication; use exclusive creation when the
    platform denies or does not support hard links (including Android).
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=str(target.parent), delete=False) as out:
            temp = Path(out.name)
            with source.open('rb') as inp:
                shutil.copyfileobj(inp, out)
            out.flush()
            os.fsync(out.fileno())
        temp.chmod(0o644)
        try:
            try:
                os.link(str(temp), str(target))
            except OSError as exc:
                if exc.errno not in _LINK_UNAVAILABLE:
                    raise
                _copy_exclusive(temp, target)
        except FileExistsError:
            raise ValueError('Resource appeared during import: {}'.format(target))
    finally:
        if temp is not None:
            temp.unlink()


def seed_defaults(data_dir, audio=True, hosts=True, source=BUNDLED_DIR):
    """Install missing bundled defaults only; never replace operator files.

    A partial voice pair is not mixed with a different release. Upstream
    snapshots accompany only newly installed host tables, so existing
    catalogs and their override history remain untouched.
    """
    from d75gateway.host_update import _read
    root, source = Path(data_dir), Path(source)
    copied = []
    if audio:
        dest = root / 'audio'
        for language in VOICE_LANGS:
            paths = [dest / (language + suffix) for suffix in ('.ambe', '.indx')]
            if any(p.exists() for p in paths):
                continue
            bank_dir = source / 'audio'
            if not all((bank_dir / p.name).is_file() for p in paths):
                continue
            check_bank(VoiceBank(bank_dir, language), language.startswith('zh_'))
            for target in paths:
                _copy_new(bank_dir / target.name, target)
                copied.append(str(target))
    if hosts:
        dest = root / 'hosts'
        for name, (_, prefix) in HOST_FILES.items():
            target, original = dest / name, source / 'hosts' / name
            if target.exists() or not original.is_file():
                continue
            _read(original, prefix)
            upstream = source / 'hosts' / 'upstream' / name
            baseline = dest / '.upstream' / name
            if upstream.is_file() and not baseline.exists():
                _read(upstream, prefix)
                _copy_new(upstream, baseline)
                copied.append(str(baseline))
            _copy_new(original, target)
            copied.append(str(target))
    return copied


DEFAULT_HOST_DIRS = (() if os.name == 'nt' else
                     ('/opt/d75gateway/hosts', '/opt/d75link/hosts',
                      '/usr/local/etc/ircddbgateway', '/usr/local/etc'))


def import_available_hosts(directory, host_dirs=DEFAULT_HOST_DIRS, log=lambda msg: None):
    """Best-effort bootstrap of missing files only; never replace an existing table."""
    from d75gateway.host_update import _read
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    for name, (remote, prefix) in HOST_FILES.items():
        target = directory / name
        if target.exists():
            continue
        for root in host_dirs:
            for filename in (name, remote):
                source = Path(root) / filename
                if not source.is_file():
                    continue
                try:
                    _read(source, prefix)
                    _copy_new(source, target)
                    log('Imported local Hosts: {} -> {}'.format(source, target))
                    break
                except (OSError, ValueError) as exc:
                    log('Local Hosts import skipped: {}: {}'.format(source, exc))
            if target.exists():
                break


def import_resources(data_dir, host_dirs, audio_dirs, voice_dirs=()):
    root = Path(data_dir)
    host_dirs = [Path(d) for d in host_dirs]
    audio_dirs = [Path(d) for d in audio_dirs]
    voice_dirs = [Path(d) for d in voice_dirs]
    plan = []
    # Validate the entire required input set before publishing any files.
    for name, (original_name, prefix) in HOST_FILES.items():
        target = root / 'hosts' / name
        if target.exists():
            host_count(target, prefix)
            continue
        source = next((d / filename for d in host_dirs for filename in (name, original_name)
                       if (d / filename).is_file()), None)
        if source is None:
            raise FileNotFoundError('Missing {}; supply --hosts-from DIR'.format(name))
        host_count(source, prefix)
        plan.append((source, target))
    for language in VOICE_LANGS:
        destination = root / 'audio'
        targets = [destination / (language + suffix) for suffix in ('.ambe', '.indx')]
        if all(p.is_file() for p in targets):
            check_bank(VoiceBank(destination, language), language.startswith('zh_'))
            continue
        if any(p.exists() for p in targets):
            raise ValueError('Incomplete existing voice pair: {}; repair it before importing'.format(language))
        candidates = audio_dirs if language in ENGLISH else voice_dirs + audio_dirs
        source_dir = next((d for d in candidates if all((d / p.name).is_file() for p in targets)), None)
        if source_dir is None:
            if language in ENGLISH:
                raise FileNotFoundError('Missing {} audio pair; supply --audio-from DIR'.format(language))
            continue
        check_bank(VoiceBank(source_dir, language), language.startswith('zh_'))
        plan.extend((source_dir / target.name, target) for target in targets)
    for source, target in plan:
        _copy_new(source, target)
        print('Imported {} -> {}'.format(source, target))
    return check_resources(root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument('--hosts-from', type=Path, action='append', help='Local host directory (repeatable; searched in order)')
    parser.add_argument('--audio-from', type=Path, action='append', help='Local English AMBE directory (repeatable)')
    parser.add_argument('--voices-from', type=Path, action='append', help='Optional local Chinese voice directory (repeatable)')
    parser.add_argument('--download-missing', action='store_true', help='Download missing local host resources from HTTPS sources')
    parser.add_argument('--hosts-source', action='append', help='HTTPS base URL; repeat for fallback order')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--install-defaults', action='store_true', help='Copy missing bundled voice banks and host tables into the data directory')
    mode.add_argument('--check', action='store_true', help='Validate existing assets without changing files')
    mode.add_argument('--init-dirs', action='store_true', help='Create empty resource directories without importing or downloading')
    args = parser.parse_args()
    try:
        if args.init_dirs:
            for name in ('audio', 'hosts'):
                (args.data_dir / name).mkdir(parents=True, exist_ok=True)
            print('Resource directories ready: {}'.format(args.data_dir.resolve()))
            return
        if args.install_defaults:
            for path in seed_defaults(args.data_dir):
                print('Installed default: ' + path)
            counts = check_resources(args.data_dir)
        elif args.check:
            counts = check_resources(args.data_dir)
        elif not (args.hosts_from or args.audio_from or args.voices_from or args.download_missing):
            for path in seed_defaults(args.data_dir):
                print('Installed default: ' + path)
            counts = check_resources(args.data_dir)
        else:
            for name in ('audio', 'hosts'):
                (args.data_dir / name).mkdir(parents=True, exist_ok=True)
            host_dirs = args.hosts_from or DEFAULT_HOST_DIRS
            audio_dirs = args.audio_from or ([] if os.name == 'nt' else ['/usr/local/etc/ircddbgateway', '/usr/local/etc/dstarrepeater', '/usr/local/etc'])
            voice_dirs = args.voices_from or ([] if os.name == 'nt' else ['/tmp/d75-voices'])
            if args.download_missing and any(
                    not (args.data_dir/'hosts'/name).is_file() and not any(
                        (Path(d)/filename).is_file() for d in host_dirs for filename in (name, remote))
                    for name,(remote,_) in HOST_FILES.items()):
                from d75gateway.host_update import refresh_hosts
                with tempfile.TemporaryDirectory() as td:
                    refresh_hosts(td, sources=args.hosts_source)
                    counts = import_resources(args.data_dir, list(host_dirs)+[td], audio_dirs, voice_dirs)
                    # Downloaded entries are known upstream data, not user overrides.
                    for name,(remote,_) in HOST_FILES.items():
                        src = Path(td)/'.upstream'/name
                        dest = args.data_dir/'hosts'/'.upstream'/name
                        if not dest.exists() and (args.data_dir/'hosts'/name).read_bytes() == (Path(td)/name).read_bytes():
                            _copy_new(src, dest)
            else:
                counts = import_resources(args.data_dir, host_dirs, audio_dirs, voice_dirs)
        for name, count in counts.items():
            print('{}: {} {}'.format(name, count, 'records' if name.startswith('hosts/') else 'frames'))
        print('Runtime resources verified: {}'.format(args.data_dir.resolve()))
    except (OSError, ValueError) as exc:
        parser.exit(1, 'ERROR: {}\n'.format(exc))


if __name__ == '__main__':
    main()
