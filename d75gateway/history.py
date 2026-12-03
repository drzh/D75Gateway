"""Local-only QSO metadata history; SQLite I/O never runs in the radio loop."""

from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import csv
import io
import math
import os
import queue
import re
import sqlite3
import threading
import time


SCHEMA = 1
MAX_PAGE = 200
MAX_EXPORT = 10000
FIELDS = ('id', 'started_at', 'ended_at', 'duration_seconds', 'voice_frames',
          'callsign', 'direction', 'target', 'protocol', 'reason')
LINK_FIELDS = ('id', 'time', 'target', 'protocol', 'event')
SCHEMA_SQL = '''
CREATE TABLE qso (
 id INTEGER PRIMARY KEY, started_at REAL NOT NULL, ended_at REAL NOT NULL,
 duration_seconds REAL NOT NULL, voice_frames INTEGER NOT NULL,
 callsign TEXT NOT NULL, direction TEXT NOT NULL CHECK(direction IN ('RX','TX')),
 target TEXT NOT NULL, protocol TEXT NOT NULL, reason TEXT NOT NULL
);
CREATE INDEX qso_time ON qso(started_at DESC, id DESC);
CREATE INDEX qso_call ON qso(callsign, started_at DESC);
CREATE INDEX qso_target ON qso(target, started_at DESC);
CREATE TABLE link_event (
 id INTEGER PRIMARY KEY, time REAL NOT NULL, target TEXT NOT NULL,
 protocol TEXT NOT NULL, event TEXT NOT NULL
);
CREATE INDEX link_time ON link_event(time DESC, id DESC);
PRAGMA user_version=1;
'''


def clean_callsign(value):
    # A remote header is untrusted. Store no arbitrary text or control chars.
    value = str(value).strip().upper()
    return value if re.fullmatch(r'[A-Z0-9][A-Z0-9 /-]{0,7}', value) else 'UNKNOWN'


def _filter(query, links=False):
    """Return parameterized SQL and bindings; no user input enters SQL syntax."""
    allowed = {'target', 'from', 'to', 'limit', 'offset'}
    if not links:
        allowed |= {'callsign', 'direction'}
    if set(query) - allowed or any(not isinstance(v, str) for v in query.values()):
        raise ValueError('Invalid history filter')
    clauses, values = [], []
    def add(sql, value):
        clauses.append(sql)
        values.append(value)
    call = query.get('callsign', '').strip().upper()
    if call:
        if not re.fullmatch(r'[A-Z0-9 /-]{1,8}', call):
            raise ValueError('Invalid callsign filter')
        add('instr(callsign, ?) > 0', call)
    target = query.get('target', '').strip().upper()
    if target:
        if not re.fullmatch(r'(REF|XRF|DCS|XLX)[0-9]{3}[A-Z]?', target):
            raise ValueError('Invalid reflector filter')
        add('substr(target,1,6) = ?' if len(target) == 6 else 'target = ?', target)
    direction = query.get('direction', '').upper()
    if direction:
        if direction not in ('RX', 'TX'):
            raise ValueError('Invalid direction filter')
        add('direction = ?', direction)
    column = 'time' if links else 'started_at'
    dates = {}
    for key, op in (('from', '>='), ('to', '<')):
        if query.get(key, ''):
            try:
                stamp = float(query[key])
            except ValueError:
                raise ValueError('Date filters must be Unix seconds')
            if not math.isfinite(stamp) or not 0 <= stamp <= 253402300799:
                raise ValueError('Invalid history date')
            dates[key] = stamp
            add(column + ' ' + op + ' ?', stamp)
    if 'from' in dates and 'to' in dates and dates['from'] >= dates['to']:
        raise ValueError('End date must follow start date')
    return (' WHERE ' + ' AND '.join(clauses) if clauses else ''), values


def _page(query, cap=MAX_PAGE):
    try:
        limit, offset = int(query.get('limit', '50')), int(query.get('offset', '0'))
    except (TypeError, ValueError):
        raise ValueError('Invalid history page')
    if not 1 <= limit <= cap or not 0 <= offset <= 1000000:
        raise ValueError('History page out of bounds')
    return limit, offset


def csv_export(rows):
    out = io.StringIO(newline='')
    writer = csv.DictWriter(out, FIELDS, extrasaction='ignore')
    writer.writeheader()
    for row in rows:
        # Protect spreadsheet users from formula-like untrusted text.
        safe = {k: ("'" + v if isinstance(v, str) and v.startswith(('=', '+', '-', '@', '\t', '\r')) else v)
                for k, v in row.items()}
        writer.writerow(safe)
    return out.getvalue()



def adif_export(rows):
    """Export RX observations, not inferred QSOs or unknown TX correspondents."""
    from d75gateway import __version__

    def field(name, value):
        # ADI is ASCII; reject controls and tag delimiters in external values.
        value = ''.join(c if 32 <= ord(c) < 127 and c not in '<>' else ' ' for c in str(value))
        return '<{}:{}>{}'.format(name, len(value), value)

    lines = ['D75Gateway RX observations; review before logging as a QSO.',
             ' '.join([field('ADIF_VER', '3.1.3'), field('PROGRAMID', 'D75Gateway'),
                       field('PROGRAMVERSION', __version__), '<EOH>'])]
    for row in rows:
        call = clean_callsign(row['callsign'])
        if row['direction'] != 'RX' or call == 'UNKNOWN' or not re.fullmatch(r'[A-Z0-9]+(?:/[A-Z0-9]+)*', call):
            continue
        try:
            start = datetime.fromtimestamp(row['started_at'], timezone.utc)
            end = datetime.fromtimestamp(row['ended_at'], timezone.utc)
        except (ValueError, OSError, OverflowError, TypeError):
            continue
        fields = [('CALL', call), ('QSO_DATE', start.strftime('%Y%m%d')),
                  ('TIME_ON', start.strftime('%H%M%S')), ('QSO_DATE_OFF', end.strftime('%Y%m%d')),
                  ('TIME_OFF', end.strftime('%H%M%S')), ('MODE', 'DIGITALVOICE'),
                  ('SUBMODE', 'DSTAR'), ('PROP_MODE', 'INTERNET'), ('SWL', 'Y'),
                  ('COMMENT', 'Observed RX stream via {}; not a confirmed QSO.'.format(row['target']))]
        lines.append(' '.join(field(name, value) for name, value in fields) + ' <EOR>')
    return '\n'.join(lines) + '\n'

class HistoryStore:
    """Single bounded writer queue; read queries use separate read-only connections."""
    def __init__(self, path, retention_days=90, log=lambda message: None, queue_size=2048):
        self.path = Path(path).resolve()
        self.retention_days, self.log = retention_days, log
        self.queue = queue.Queue(maxsize=queue_size)
        self.stop_event = threading.Event()
        self.dropped = 0
        self.error = None
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # New metadata stores are private on POSIX. Windows inherits profile ACLs.
        try:
            fd = os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        with closing(sqlite3.connect(str(self.path), timeout=2)) as db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version == 0:
                if db.execute("SELECT 1 FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' LIMIT 1").fetchone():
                    raise ValueError('History path is an unrelated SQLite database')
                db.executescript('BEGIN;\n' + SCHEMA_SQL + '\nCOMMIT;')
            elif version != SCHEMA:
                raise ValueError('Unsupported history database schema: ' + str(version))
            # Refuse a malformed schema before starting the writer.
            db.execute('SELECT ' + ','.join(FIELDS) + ' FROM qso LIMIT 0')
            db.execute('SELECT ' + ','.join(LINK_FIELDS) + ' FROM link_event LIMIT 0')
            mode = db.execute('PRAGMA journal_mode=WAL').fetchone()[0]
            if mode.lower() != 'wal':
                raise ValueError('History requires SQLite WAL support; use a local writable disk')
        self.thread = threading.Thread(target=self._work, name='qso-history', daemon=True)
        self.thread.start()

    def submit(self, kind, row):
        # No SQL, disk I/O or waiting for a queue slot on the radio thread.
        if self.stop_event.is_set() or not self.thread.is_alive():
            self.dropped += 1
            return
        try:
            self.queue.put_nowait((kind, row))
        except queue.Full:
            self.dropped += 1

    def status(self):
        return dict(enabled=True, available=self.thread.is_alive() and not self.stop_event.is_set(),
                    retention_days=self.retention_days, queued=self.queue.qsize(),
                    dropped=self.dropped, error=self.error)

    def _work(self):
        try:
            with closing(sqlite3.connect(str(self.path), timeout=2)) as db:
                db.execute('PRAGMA synchronous=NORMAL')
                next_prune = 0.0
                while not self.stop_event.is_set() or not self.queue.empty():
                    batch = []
                    try:
                        batch.append(self.queue.get(timeout=.25))
                        while len(batch) < 128:
                            batch.append(self.queue.get_nowait())
                    except queue.Empty:
                        pass
                    now = time.time()
                    prune = self.retention_days and now >= next_prune
                    if not batch and not prune:
                        continue
                    try:
                        with db:
                            for kind, row in batch:
                                if kind == 'qso':
                                    db.execute('INSERT INTO qso (' + ','.join(FIELDS[1:]) + ') VALUES (?,?,?,?,?,?,?,?,?)', row)
                                elif kind == 'link':
                                    db.execute('INSERT INTO link_event (time,target,protocol,event) VALUES (?,?,?,?)', row)
                            if prune:
                                cutoff = now - self.retention_days * 86400
                                db.execute('DELETE FROM qso WHERE started_at < ?', (cutoff,))
                                db.execute('DELETE FROM link_event WHERE time < ?', (cutoff,))
                        self.error = None
                    except (sqlite3.Error, OSError) as exc:
                        self.dropped += len(batch)
                        self.error = str(exc)[:200]
                        self.log('History write failed; gateway continues: ' + self.error)
                    finally:
                        for _ in batch:
                            self.queue.task_done()
                        if prune:
                            next_prune = now + (3600 if self.error else 86400)
        except (sqlite3.Error, OSError) as exc:
            self.error = str(exc)[:200]
            self.log('History writer stopped; gateway continues: ' + self.error)

    def close(self):
        self.stop_event.set()
        self.thread.join(timeout=5)
        if self.thread.is_alive():
            self.log('History writer did not drain before shutdown; queued metadata may be lost')

    def _read(self):
        db = sqlite3.connect(self.path.as_uri() + '?mode=ro', uri=True, timeout=2)
        db.row_factory = sqlite3.Row
        return db

    def page(self, query, links=False, export=False):
        where, params = _filter(query, links)
        if export:
            # Export is intentionally bounded, independent of the page size.
            limit, offset = MAX_EXPORT, 0
        else:
            limit, offset = _page(query)
        table, column, fields = ('link_event', 'time', LINK_FIELDS) if links else ('qso', 'started_at', FIELDS)
        sql = 'SELECT ' + ','.join(fields) + ' FROM ' + table + where + ' ORDER BY ' + column + ' DESC,id DESC LIMIT ? OFFSET ?'
        with closing(self._read()) as db:
            rows = [dict(r) for r in db.execute(sql, params + [limit + 1, offset])]
        return dict(rows=rows[:limit], offset=offset, limit=limit, has_more=len(rows)>limit)

    def last_heard(self, query):
        query = dict(query, direction='RX')
        where, params = _filter(query)
        limit, offset = _page(query)
        # Use a bounded result and a correlated indexed selection per callsign.
        # Apply the same filters to both the candidate and the latest-row lookup.
        sql = ('SELECT ' + ','.join(FIELDS) + ' FROM qso WHERE id IN ('
               'SELECT max(id) FROM qso' + where + ' GROUP BY callsign) '
               'ORDER BY started_at DESC,id DESC LIMIT ? OFFSET ?')
        with closing(self._read()) as db:
            rows = [dict(r) for r in db.execute(sql, params + [limit + 1, offset])]
        return dict(rows=rows[:limit], offset=offset, limit=limit, has_more=len(rows)>limit)

    def recent_links(self):
        with closing(self._read()) as db:
            rows = [dict(row) for row in db.execute(
                "SELECT target,max(time) AS time FROM link_event WHERE event IN ('linked','read_only') GROUP BY target ORDER BY time DESC LIMIT 20")]
        return dict(rows=rows)

    def favorite_activity(self, targets):
        """Bounded query of retained, successful link events for selected favorites."""
        if len(targets) > 100 or any(not re.fullmatch(r'(REF|XRF|DCS|XLX)[0-9]{3}[A-Z]', t) for t in targets):
            raise ValueError('Invalid favorite targets')
        if not targets:
            return []
        sql = ("SELECT target,max(time) AS time,count(*) AS count FROM link_event "
               "WHERE event IN ('linked','read_only') AND target IN (" + ','.join('?' for _ in targets) +
               ') GROUP BY target ORDER BY target')
        with closing(self._read()) as db:
            return [dict(row) for row in db.execute(sql, targets)]

    def stats(self, query, now=None):
        where, params = _filter(query)
        now = time.time() if now is None else now
        result = {}
        with closing(self._read()) as db:
            for days in (1, 7, 30):
                sql = ('SELECT direction, count(*) AS transmissions, count(DISTINCT callsign) AS callsigns, '
                       'coalesce(sum(duration_seconds),0) AS duration_seconds, '
                       'coalesce(sum(voice_frames),0) AS voice_frames FROM qso' +
                       where + (' AND ' if where else ' WHERE ') +
                       'started_at >= ? AND started_at <= ? GROUP BY direction')
                directions = {d: dict(transmissions=0, callsigns=0, duration_seconds=0, voice_frames=0) for d in ('RX','TX')}
                for row in db.execute(sql, params + [now-days*86400, now]):
                    value = dict(row)
                    directions[value.pop('direction')] = value
                result[str(days)] = directions
        return dict(windows=result, generated_at=now)


class HistoryReader:
    """Read existing metadata while the managed radio worker is stopped."""
    _read = HistoryStore._read
    page = HistoryStore.page
    stats = HistoryStore.stats
    last_heard = HistoryStore.last_heard
    recent_links = HistoryStore.recent_links
    favorite_activity = HistoryStore.favorite_activity

    def __init__(self, path, retention_days):
        self.path = Path(path).resolve()
        self.retention_days = retention_days
        with closing(self._read()) as db:
            if db.execute('PRAGMA user_version').fetchone()[0] != SCHEMA:
                raise ValueError('Unsupported history database schema')
            db.execute('SELECT ' + ','.join(FIELDS) + ' FROM qso LIMIT 0')
            db.execute('SELECT ' + ','.join(LINK_FIELDS) + ' FROM link_event LIMIT 0')

    def status(self):
        return dict(enabled=True, available=True, retention_days=self.retention_days,
                    queued=0, dropped=None, error=None, read_only=True)


class SessionHistory:
    """In-memory stream bookkeeping owned exclusively by the radio thread."""
    def __init__(self, store, clock=time.time):
        self.store, self.clock = store, clock
        self.active = {}
        self.last_link = None

    def begin(self, direction, callsign, target, protocol, now):
        self.end(direction, now, 'interrupted')
        self.active[direction] = [now, self.clock(), clean_callsign(callsign), target, protocol, 0]

    def voice(self, direction):
        if direction in self.active:
            self.active[direction][5] += 1

    def end(self, direction, now, reason):
        record = self.active.pop(direction, None)
        if record is None:
            return
        started, wall, call, target, protocol, frames = record
        duration = round(max(0., now - started), 3)
        self.store.submit('qso', (wall, wall + duration, duration, frames, call,
                                  direction, target or '', protocol or '', reason))

    def link_state(self, state, target, protocol):
        if state in ('rw', 'ro'):
            current = (target, protocol, state)
            if self.last_link != current:
                self.store.submit('link', (self.clock(), target or '', protocol or '',
                                           'linked' if state == 'rw' else 'read_only'))
                self.last_link = current
        elif self.last_link:
            previous, transport, _ = self.last_link
            self.store.submit('link', (self.clock(), previous or '', transport or '',
                                       'unlinked' if state == 'idle' or previous != target else 'lost'))
            self.last_link = None
        if state == 'refused':
            self.store.submit('link', (self.clock(), target or '', protocol or '', 'refused'))

    def finish(self, now, reason='disconnected'):
        for direction in tuple(self.active):
            self.end(direction, now, reason)
        if self.last_link:
            target, protocol, _ = self.last_link
            self.store.submit('link', (self.clock(), target or '', protocol or '', reason))
            self.last_link = None
