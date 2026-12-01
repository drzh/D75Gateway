"""Read-only enumeration of remembered Windows Classic Bluetooth devices."""
import os


def paired_devices():
    if os.name != 'nt':
        return []  # Manual MAC input remains available on all platforms.
    import ctypes as c
    from ctypes import wintypes as w
    class Search(c.Structure):
        _fields_ = [('dwSize', w.DWORD), ('authenticated', w.BOOL),
                    ('remembered', w.BOOL), ('unknown', w.BOOL), ('connected', w.BOOL),
                    ('inquiry', w.BOOL), ('timeout', c.c_ubyte), ('radio', w.HANDLE)]
    class SystemTime(c.Structure):
        _fields_ = [(name, w.WORD) for name in ('year','month','day_of_week','day','hour','minute','second','milliseconds')]
    class Info(c.Structure):
        _fields_ = [('dwSize', w.DWORD), ('address', c.c_ulonglong), ('device_class', w.ULONG),
                    ('connected', w.BOOL), ('remembered', w.BOOL), ('authenticated', w.BOOL),
                    ('last_seen', SystemTime), ('last_used', SystemTime), ('name', w.WCHAR * 248)]
    api = c.WinDLL('bthprops.cpl', use_last_error=True)
    api.BluetoothFindFirstDevice.argtypes = (c.POINTER(Search), c.POINTER(Info))
    api.BluetoothFindFirstDevice.restype = w.HANDLE
    api.BluetoothFindNextDevice.argtypes = (w.HANDLE, c.POINTER(Info))
    api.BluetoothFindNextDevice.restype = w.BOOL
    api.BluetoothFindDeviceClose.argtypes = (w.HANDLE,)
    api.BluetoothFindDeviceClose.restype = w.BOOL
    search, info = Search(), Info()
    search.dwSize, info.dwSize = c.sizeof(Search), c.sizeof(Info)
    search.authenticated = search.remembered = search.connected = True
    handle = api.BluetoothFindFirstDevice(c.byref(search), c.byref(info))
    if not handle:
        err = c.get_last_error()
        if err in (0, 259, 1168):  # No cached devices.
            return []
        raise c.WinError(err)
    results = {}
    try:
        while True:
            address = ':'.join('{:02X}'.format((info.address >> i) & 255) for i in range(40, -1, -8))
            if info.authenticated:
                results[address] = dict(address=address, name=info.name, connected=bool(info.connected))
            info.dwSize = c.sizeof(Info)
            if not api.BluetoothFindNextDevice(handle, c.byref(info)):
                break
    finally:
        api.BluetoothFindDeviceClose(handle)
    return sorted(results.values(), key=lambda x: ('TH-D75' not in x['name'].upper(), x['name'], x['address']))


def connection_hint(exc):
    code = getattr(exc, 'winerror', None)
    if code == 10050:
        return 'Windows Bluetooth unavailable: enable the adapter and detach it from WSL.'
    if code == 10051:
        return 'Bluetooth link unreachable: check terminal mode; remove the old pairing on both devices and pair again.'
    if code == 10060:
        return 'Bluetooth connection timed out: check range, radio power and competing connections.'
    if code == 10013:
        return 'Bluetooth access denied: check pairing, permissions and competing applications.'
    return None
