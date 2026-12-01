"""Low-frequency background sampling. Unavailable readings remain null."""
from collections import deque
from pathlib import Path
import os
import platform
import shutil
import threading
import time


def linux_values():
    cpu = None
    values = {}
    try:
        fields = [int(x) for x in Path('/proc/stat').read_text().splitlines()[0].split()[1:9]]
        cpu = (sum(fields), fields[3] + fields[4])
    except (OSError, ValueError, IndexError):
        pass
    try:
        mem = {line.split(':')[0]: int(line.split()[1]) * 1024 for line in Path('/proc/meminfo').read_text().splitlines() if len(line.split()) >= 2}
        values.update(memory_total=mem['MemTotal'], memory_used=mem['MemTotal'] - mem['MemAvailable'])
    except (OSError, ValueError, KeyError):
        pass
    try:
        values['process_memory'] = int(Path('/proc/self/statm').read_text().split()[1]) * os.sysconf('SC_PAGE_SIZE')
    except (OSError, ValueError, IndexError):
        pass
    # Only report an identified CPU sensor; a generic thermal zone may be unrelated.
    try:
        for zone in Path('/sys/class/thermal').glob('thermal_zone*'):
            if (zone / 'type').read_text().strip().lower() in ('cpu-thermal', 'cpu_thermal', 'x86_pkg_temp', 'cpu'):
                value = float((zone / 'temp').read_text()) / 1000
                if -20 <= value <= 150:
                    values['cpu_temperature_c'] = value
                    break
    except (OSError, ValueError):
        pass
    return cpu, values


def windows_values():
    import ctypes as c
    from ctypes import wintypes as w
    api = c.WinDLL('kernel32', use_last_error=True)
    class Memory(c.Structure):
        _fields_ = [('size', w.DWORD), ('load', w.DWORD)] + [(n, c.c_ulonglong) for n in ('total', 'available', 'page_total', 'page_available', 'virtual_total', 'virtual_available', 'extended_available')]
    class ProcessMemory(c.Structure):
        _fields_ = [('size', w.DWORD), ('faults', w.DWORD)] + [(n, c.c_size_t) for n in ('peak_working', 'working', 'peak_paged', 'paged', 'peak_nonpaged', 'nonpaged', 'pagefile', 'peak_pagefile')]
    cpu, values = None, {}
    idle, kernel, user = w.FILETIME(), w.FILETIME(), w.FILETIME()
    api.GetSystemTimes.argtypes = (c.POINTER(w.FILETIME),) * 3
    api.GetSystemTimes.restype = w.BOOL
    def ticks(ft):
        return (ft.dwHighDateTime << 32) | ft.dwLowDateTime
    if api.GetSystemTimes(c.byref(idle), c.byref(kernel), c.byref(user)):
        cpu = (ticks(kernel) + ticks(user), ticks(idle))
    mem = Memory(); mem.size = c.sizeof(mem)
    api.GlobalMemoryStatusEx.argtypes = (c.POINTER(Memory),)
    api.GlobalMemoryStatusEx.restype = w.BOOL
    if api.GlobalMemoryStatusEx(c.byref(mem)):
        values.update(memory_total=mem.total, memory_used=mem.total - mem.available)
    pm = ProcessMemory(); pm.size = c.sizeof(pm)
    ps = c.WinDLL('psapi', use_last_error=True)
    ps.GetProcessMemoryInfo.argtypes = (w.HANDLE, c.POINTER(ProcessMemory), w.DWORD)
    ps.GetProcessMemoryInfo.restype = w.BOOL
    api.GetCurrentProcess.restype = w.HANDLE
    if ps.GetProcessMemoryInfo(api.GetCurrentProcess(), c.byref(pm), pm.size):
        values['process_memory'] = pm.working
    return cpu, values


class SystemMonitor:
    def __init__(self, directory, interval=2.0, history_path=None):
        self.directory = Path(directory)
        self.history_path = Path(history_path) if history_path else self.directory / 'history.sqlite3'
        self.interval = interval
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        self.latest = {}
        self.series = deque(maxlen=60)
        self.started = time.perf_counter()
        self.worker = threading.Thread(target=self._work, name='system-monitor', daemon=True)
        self.worker.start()

    def _work(self):
        prev = None
        while not self.stop_event.is_set():
            now, process = time.perf_counter(), time.process_time()
            try:
                cpu, values = windows_values() if os.name == 'nt' else linux_values()
            except (OSError, AttributeError, ValueError):
                cpu, values = None, {}
            sample = dict(system_cpu_pct=None, process_cpu_pct=None, memory_total=None,
                          memory_used=None, process_memory=None, cpu_temperature_c=None,
                          disk_free=None, history_bytes=None, os=platform.system(),
                          architecture=platform.machine(), application_uptime=int(now - self.started),
                          clock=time.get_clock_info('perf_counter' if os.name == 'nt' else 'monotonic').implementation)
            sample.update(values)
            if prev:
                elapsed = now - prev[0]
                if elapsed > 0:
                    sample['process_cpu_pct'] = round(100 * (process - prev[1]) / elapsed, 1)
                if cpu and prev[2]:
                    total, idle = cpu[0] - prev[2][0], cpu[1] - prev[2][1]
                    if total > 0:
                        sample['system_cpu_pct'] = round(max(0, min(100, 100 * (total - idle) / total)), 1)
            prev = (now, process, cpu)
            try:
                sample['disk_free'] = shutil.disk_usage(str(self.directory)).free
            except OSError:
                pass
            try:
                sample['history_bytes'] = sum(p.stat().st_size for p in (self.history_path, Path(str(self.history_path) + '-wal')) if p.exists())
            except OSError:
                pass
            with self.lock:
                self.latest = sample
                self.series.append(dict(time=time.time(), process_cpu_pct=sample['process_cpu_pct'], system_cpu_pct=sample['system_cpu_pct']))
            self.stop_event.wait(self.interval)

    def status(self):
        with self.lock:
            return dict(self.latest, samples=list(self.series))

    def close(self):
        self.stop_event.set()
        self.worker.join(timeout=3)
