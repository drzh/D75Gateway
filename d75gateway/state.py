"""Atomic persistent link-intent storage."""

from pathlib import Path
import json
import os
import tempfile

from d75gateway.hosts import ALL_RE


class LinkStateStore:
    """Remember user intent, including explicit unlink, not just the last ACK.

    A missing file uses the CLI default. A corrupt/incompatible file is not
    silently overwritten or used to initiate a network connection.
    """
    def __init__(self, path, callsign, module, fallback, hosts, log,
                 force=False):
        self.path = Path(path) if path else None
        self.callsign, self.module, self.log = callsign, module, log
        self.desired, self.last_confirmed, self.refused = fallback, None, False
        self.dirty, self.retry_at = False, 0.0
        if self.path is None:
            return
        if force:
            self.dirty = True
            self.log('State override: using CLI reflector ' + str(fallback))
            return
        try:
            with self.path.open('r', encoding='utf-8') as f:
                raw = f.read(16385)
            if len(raw) > 16384:
                raise ValueError('state file too large')
            data = json.loads(raw)
            if (not isinstance(data, dict) or data.get('schema') != 1 or
                    data.get('callsign') != callsign or data.get('local_module') != module):
                raise ValueError('schema or radio identity mismatch')
            desired, confirmed, refused = (data['desired'], data['last_confirmed'], data['refused'])
            for value in (desired, confirmed):
                if value is not None and (not isinstance(value, str) or not ALL_RE.fullmatch(value)):
                    raise ValueError('invalid reflector in state')
            if type(refused) is not bool or (refused and desired is None):
                raise ValueError('invalid refusal flag')
            if desired and desired[:6] not in hosts:
                raise ValueError('saved target is missing from current Hosts')
            self.desired, self.last_confirmed, self.refused = desired, confirmed, refused
            self.log('Restored state: desired={} last_confirmed={} refused={}'.format(desired, confirmed, refused))
        except FileNotFoundError:
            self.dirty = True
            self.log('No saved state; using CLI startup target ' + str(fallback))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self.desired, self.last_confirmed, self.refused = None, None, False
            self.log('State unreadable or invalid: {}; starting unlinked, preserving file'.format(exc))

    def update(self, desired, confirmed=None, refused=False, explicit=False):
        new = (desired, confirmed if confirmed is not None else self.last_confirmed, refused)
        if new != (self.desired, self.last_confirmed, self.refused) or explicit:
            self.desired, self.last_confirmed, self.refused = new
            self.dirty = self.path is not None
            if explicit:
                self.retry_at = 0.0

    def flush(self, now, force=False):
        if not self.dirty:
            return True
        if not force and now < self.retry_at:
            return False
        temp = None
        try:
            data = dict(schema=1, callsign=self.callsign, local_module=self.module,
                        desired=self.desired, last_confirmed=self.last_confirmed,
                        refused=self.refused)
            # Same directory gives atomic replace, including after a crash. Do
            # not create arbitrary directories or remount the Pi-Star root.
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8',
                    dir=str(self.path.parent), prefix='.' + self.path.name + '.',
                    delete=False) as f:
                temp = f.name
                json.dump(data, f, sort_keys=True, indent=2)
                f.write('\n')
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp, str(self.path))
            temp = None
            # Flush directory metadata as well; if this fails, report that
            # durability is not guaranteed and retry at the next idle period.
            fd = os.open(str(self.path.parent), os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
            self.dirty, self.retry_at = False, 0.0
            self.log('Saved link state: desired={} last_confirmed={} refused={}'.format(
                self.desired, self.last_confirmed, self.refused))
            return True
        except OSError as exc:
            self.retry_at = now + 30.0
            self.log('WARNING: state not durably saved ({}); using RAM, retry in 30s'.format(exc))
            return False
        finally:
            if temp is not None:
                try:
                    os.unlink(temp)
                except OSError:
                    pass
