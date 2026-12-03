"""Bounded HTTPS host refresh; preserve operator overrides and publish off the radio loop."""
import argparse
from collections.abc import Mapping
import ipaddress
import json
import os
from pathlib import Path
import re
import tempfile
import threading
import time
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit
from urllib.error import HTTPError
from d75gateway import __version__
from d75gateway.platform_io import exclusive_file_lock, monotonic

from d75gateway.hosts import load_multi_hosts
from d75gateway.resource_setup import HOST_FILES, DEFAULT_DATA_DIR

BASE = 'https://www.pistar.uk/downloads/'
# PA7LIM publishes these host-list URLs for BlueDV; availability may change.
DEFAULT_SOURCES = (BASE, 'https://hosts.pa7lim.nl/hosts/bluedv/')
HOST_PREFIX = {remote: prefix for remote, prefix in HOST_FILES.values()}

MAX_BYTES = 2 * 1024 * 1024


def _address_ok(value):
    try:
        return ipaddress.ip_address(value).version == 4
    except ValueError:
        labels = value.rstrip('.').split('.')
        return (len(value) <= 253 and not all(c.isdigit() or c == '.' for c in value)
                and all(re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?', s) for s in labels))


def parse_table(raw, prefix, source, allow_empty=False):
    """Preserve recognized host records (including alphanumeric IDs and metadata)."""
    if len(raw) > MAX_BYTES:
        raise ValueError('Oversized host list: ' + str(source))
    entries = {}
    for line in raw.decode('utf-8-sig').splitlines():
        parts = line.split('#', 1)[0].split()
        if not parts:
            continue
        name = parts[0].upper()
        if not (re.fullmatch(prefix + r'[A-Z0-9]{3}', name) or
                (prefix != 'REF' and re.fullmatch(r'XLX[A-Z0-9]{3}', name))):
            continue
        if len(parts) < 2 or not _address_ok(parts[1]):
            raise ValueError('Invalid host record {} in {}'.format(name, source))
        # Preserve upstream lock markers/other fields; runtime still reads address only.
        record = ' '.join(parts[1:])
        if not record.isascii() or any(ord(c)<32 for c in record):
            raise ValueError('Invalid host metadata in ' + str(source))
        entries[name] = record
    if not entries and not allow_empty:
        raise ValueError('Empty or unsupported host list: ' + str(source))
    return entries


def normalize_sources(sources=None):
    result = []
    for source in DEFAULT_SOURCES if sources is None else sources:
        url = urlsplit(source)
        if (url.scheme != 'https' or not url.hostname or url.username or url.password
                or url.query or url.fragment):
            raise ValueError('Hosts source must be an HTTPS base URL without credentials, query or fragment')
        result.append(source.rstrip('/') + '/')
    if not result or len(result) > 8:
        raise ValueError('Specify 1-8 HTTPS Hosts sources')
    return tuple(result)


class HTTPSRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).scheme != 'https':
            raise ValueError('Host download redirected away from HTTPS')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(filename, sources=None, previous_count=0, opener=None):
    """Return validated bytes and the actual source URL; try another source on failure."""
    if filename not in HOST_PREFIX:
        raise ValueError('Unsupported host filename: ' + filename)
    opener = opener or build_opener(HTTPSRedirect()).open
    failures = []
    for base in normalize_sources(sources):
        url = base + filename
        try:
            req = Request(url, headers={'User-Agent': 'D75Gateway/' + __version__,
                                        'Accept': 'text/plain, application/octet-stream;q=0.9'})
            with opener(req, timeout=12) as response:
                final_url = response.geturl()
                if urlsplit(final_url).scheme != 'https':
                    raise ValueError('Host download redirected away from HTTPS')
                data = response.read(MAX_BYTES + 1)
            table = parse_table(data, HOST_PREFIX[filename], url)
            if previous_count and len(table) < max(1, previous_count // 2):
                raise ValueError('Suspicious host list shrinkage')
            return data, final_url
        except (OSError, ValueError) as exc:
            # Python 3.9 HTTPError may have no initialized file wrapper when
            # the response body is absent. Do not let cleanup mask the HTTP error.
            if isinstance(exc, HTTPError) and exc.fp is not None:
                try:
                    exc.close()
                except OSError:
                    pass  # Preserve the original failure and try the next source.
            failures.append('{}: {}'.format(url, str(exc)[:180]))
    raise OSError('All Hosts sources failed for {}: {}'.format(filename, '; '.join(failures)))


def _read(path, prefix, allow_empty=False):
    with path.open('rb') as f:
        return parse_table(f.read(MAX_BYTES + 1), prefix, path, allow_empty)


def _encode(table):
    return ''.join('{} {}\n'.format(k, v) for k, v in sorted(table.items())).encode('ascii')


def _atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.'+path.name+'.', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.chmod(name, 0o644)
        os.replace(name, str(path))
    finally:
        if os.path.exists(name):
            os.unlink(name)


def refresh_hosts(directory, missing_only=False, fetch=None, sources=None):
    """Serialize refreshes from the gateway and the maintenance CLI."""
    directory = Path(directory)
    if missing_only and all((directory/name).is_file() for name in HOST_FILES):
        return {}
    directory.mkdir(parents=True, exist_ok=True)
    # Do not mistake an error raised by a download for lock contention.
    from contextlib import ExitStack
    with ExitStack() as stack:
        try:
            stack.enter_context(exclusive_file_lock(directory / '.update.lock'))
        except BlockingIOError as exc:
            raise ValueError('Another Hosts update is in progress') from exc
        return _refresh_locked(directory, missing_only, fetch, sources)


def _refresh_locked(directory, missing_only=False, fetch=None, sources=None):
    """Fetch/validate every selected file before writing any. Never overwrite unknown overrides.

    For first migration, all existing differences are considered local overrides. Later
    refreshes compare with the last upstream snapshot. Explicit *.local.txt always wins.
    Snapshots are written after merged files: if interrupted, the next run conservatively
    treats differences as local. Individual files are atomic; a disk error can leave a
    partially updated set, never a partially written table.
    """
    directory = Path(directory)
    plan = []
    for name, (remote, prefix) in HOST_FILES.items():
        path = directory / name
        if missing_only and path.is_file():
            continue
        old = _read(path, prefix) if path.exists() else {}
        upstream_path = directory / '.upstream' / name
        previous = _read(upstream_path, prefix) if upstream_path.exists() else {}
        if fetch is None:
            raw, source = download(remote, sources, len(previous))
        else:
            raw, source = fetch(remote), 'injected/local source'
        new = parse_table(raw, prefix, remote)
        # Reject severe unexplained shrinkage (HTML/partial upstream file protection).
        if previous and len(new) < max(1, len(previous) // 2):
            raise ValueError('Suspicious host list shrinkage: ' + remote)
        custom = {k: v for k, v in old.items() if previous.get(k) != v}
        # On migration, differences from the first official fetch are protected.
        local = directory / (path.stem + '.local.txt')
        if local.exists():
            custom.update(_read(local, prefix, True))
        merged = dict(new, **custom)
        plan.append((path, upstream_path, merged, new, len(custom), source))
    for path, upstream_path, merged, new, _, _ in plan:
        # Retain one exact previous version for recovery, including comments.
        if path.is_file():
            _atomic(directory / '.previous' / path.name, path.read_bytes())
        _atomic(path, _encode(merged))
        _atomic(upstream_path, _encode(new))
    summary = {path.name: {'records': len(merged), 'preserved': count, 'source': source}
               for path, _, merged, _, count, source in plan}
    if summary:
        previous_status = read_refresh_status(directory)
        tables = dict(previous_status.get('summary', {}), **summary)
        _atomic(directory / '.refresh.json', json.dumps({'last': time.time(), 'summary': tables},
                                                        indent=2).encode('utf-8'))
    return summary


def read_refresh_status(directory):
    try:
        with (Path(directory) / '.refresh.json').open(encoding='utf-8') as f:
            data = json.loads(f.read(32768))
        if not isinstance(data, dict) or not isinstance(data.get('summary'), dict):
            return {}
        if not isinstance(data.get('last'), (int, float)) or not 0 < data['last'] <= time.time():
            return {}
        return data
    except (OSError, ValueError):
        return {}



class HostCatalog(Mapping):
    """Replace a dictionary reference, not its contents; readers see a complete snapshot."""
    def __init__(self, entries): self._entries = dict(entries)
    def __getitem__(self, key): return self._entries[key]
    def __iter__(self): return iter(self._entries)
    def __len__(self): return len(self._entries)
    def snapshot(self): return self._entries.copy()
    def replace(self, entries, keep=()):
        new = dict(entries)
        for key in keep:
            if key and key not in new and key in self._entries:
                new[key] = self._entries[key]
        self._entries = new


class HostUpdater:
    """One worker, no HTTP/fsync on the radio thread, no duplicate downloads."""
    def __init__(self, directory, protocol, hours, log, fetch=None, sources=None, initial_refresh=False, allow_download=True):
        self.directory, self.protocol, self.hours, self.log = directory, protocol, hours, log
        self.fetch = fetch
        self.allow_download = allow_download
        self.callback = None
        self.edit_result = False
        self.sources = normalize_sources(sources)
        self.lock = threading.Lock()
        self.running = False
        self.closed = False
        self.worker = None
        self.next_at = monotonic() if initial_refresh and hours else (monotonic() + hours * 3600 if hours else float('inf'))
        previous = read_refresh_status(directory)
        self.result = None
        self.last = previous.get('last')
        self.error = None
        self.summary = previous.get('summary', {})

    def status(self):
        with self.lock:
            return dict(enabled=self.allow_download, editable=True, running=self.running or self.result is not None, last=self.last,
                        error=self.error, summary=dict(self.summary), hours=self.hours,
                        periodic=bool(self.hours), sources=list(self.sources))

    def configure(self, hours):
        if not self.allow_download:
            raise ValueError('Online host updates disabled')
        if (isinstance(hours, bool) or not isinstance(hours, (int, float))
                or not (hours == 0 or 1 <= hours <= 720)):
            raise ValueError('Refresh interval must be 0 or 1-720 hours')
        with self.lock:
            self.hours = hours
            self.next_at = monotonic() + hours * 3600 if hours else float('inf')

    def request(self, callback=None, edit=None):
        with self.lock:
            if self.closed or self.running or self.result is not None:
                return False
            if edit is None and not self.allow_download:
                return False
            self.running = True
            self.error = None
            self.callback = callback
            self.edit_result = edit is not None
            self.worker = threading.Thread(target=self._work, args=(edit,), daemon=True, name='host-update')
            self.worker.start()
        return True

    def close(self):
        with self.lock:
            self.closed = True
            self.result = None
            callback, self.callback = self.callback, None
            worker = self.worker
        if callback:
            callback('cancelled', 'Gateway stopped before catalog application; disk changes may have been saved')
        if worker:
            worker.join()

    def _work(self, edit=None):
        try:
            if edit is not None:
                from d75gateway.host_overrides import edit as edit_hosts
                edit_hosts(self.directory, edit)
                summary = None
            else:
                summary = refresh_hosts(self.directory, fetch=self.fetch, sources=self.sources)
            entries = load_multi_hosts(self.directory, self.protocol)
            with self.lock:
                if not self.closed:
                    self.result = entries
                    if summary is not None:
                        self.summary = summary
            self.log('Hosts loaded: {} reflector names; applying on gateway thread'.format(len(entries)))
        except Exception as exc:
            with self.lock:
                self.error = str(exc)[:300]
                callback, self.callback = self.callback, None
            if callback:
                callback('failed', str(exc))
            self.log('Hosts operation failed; current runtime catalog retained: ' + str(exc))
        finally:
            with self.lock:
                self.running = False
                if edit is None:
                    self.next_at = (monotonic() + (min(3600, self.hours*3600) if self.error else self.hours*3600)
                                    if self.hours else float('inf'))

    def tick(self, catalog, now, keep=()):
        with self.lock:
            result, self.result = self.result, None
            due = self.allow_download and not self.running and now >= self.next_at
            if result is not None:
                catalog.replace(result, keep)
                if not self.edit_result:
                    self.last = time.time()
                callback, self.callback = self.callback, None
            else:
                callback = None
        if callback:
            callback('completed', 'Host catalog applied')
        if due:
            self.request()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--hosts-dir', type=Path, help='Override the default local hosts directory')
    p.add_argument('--missing-only', action='store_true')
    p.add_argument('--hosts-source', action='append', help='HTTPS base URL; repeat for fallback order (replaces defaults)')
    args = p.parse_args()
    try:
        if args.hosts_dir is None:
            from d75gateway.resource_setup import seed_defaults
            seed_defaults(DEFAULT_DATA_DIR, audio=False)
        print(json.dumps(refresh_hosts(args.hosts_dir or DEFAULT_DATA_DIR / 'hosts', args.missing_only, sources=args.hosts_source), indent=2))
    except (OSError, ValueError) as exc:
        p.exit(1, 'ERROR: {}\n'.format(exc))


if __name__ == '__main__':
    main()
