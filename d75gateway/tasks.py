"""Bounded, thread-safe feedback for accepted management operations."""
from collections import OrderedDict
import threading
import uuid
from d75gateway.platform_io import monotonic

TERMINAL = ('completed', 'failed', 'cancelled', 'timeout')


class TaskBook:
    def __init__(self, limit=128, clock=None):
        self.clock = clock or (lambda: monotonic())
        self.lock = threading.RLock()
        self.rows = OrderedDict()
        self.limit = limit
        self.epoch = uuid.uuid4().hex

    def create(self, action, target=None, queue_seconds=30):
        with self.lock:
            self.expire()
            while len(self.rows) >= self.limit:
                old = next((k for k, v in self.rows.items() if v['state'] in TERMINAL), None)
                if old is None:
                    raise ValueError('Too many outstanding tasks')
                del self.rows[old]
            key = uuid.uuid4().hex
            self.rows[key] = dict(id=key, action=action, target=target, state='queued',
                                  detail='', deadline=self.clock()+queue_seconds)
            return key

    def set(self, key, state, detail='', seconds=None):
        with self.lock:
            row = self.rows.get(key)
            if not row or row['state'] in TERMINAL:
                return False
            if state == 'running' and row['state'] != 'queued':
                return False
            row.update(state=state, detail=str(detail)[:500],
                       deadline=self.clock()+seconds if seconds is not None else None)
            return True

    def get(self, key):
        with self.lock:
            self.expire()
            row = self.rows.get(key)
            return self.public(row) if row else None

    @staticmethod
    def public(row):
        return {k:v for k,v in row.items() if k != 'deadline'}

    def expire(self):
        with self.lock:
            now = self.clock()
            for row in self.rows.values():
                if row['state'] not in TERMINAL and row['deadline'] is not None and now >= row['deadline']:
                    row.update(state='timeout', detail=('Command expired while queued' if row['state']=='queued' else
                               'Confirmation deadline elapsed; automatic recovery may continue'), deadline=None)

    def snapshot(self):
        with self.lock:
            self.expire()
            return [self.public(v) for v in self.rows.values()]
