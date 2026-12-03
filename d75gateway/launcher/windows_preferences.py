"""Opt-in Windows desktop preferences; no service or machine-wide changes."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.request import Request, urlopen

RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
RUN_NAME = 'D75Gateway'
RELEASE_API = 'https://api.github.com/repos/drzh/D75Gateway/releases/latest'
RELEASE_PAGE = 'https://github.com/drzh/D75Gateway/releases'


def autostart_command():
    if not getattr(sys, 'frozen', False) or Path(sys.executable).name.lower() != 'd75gateway.exe':
        raise ValueError('Autostart requires the packaged graphical executable')
    return subprocess.list2cmdline([sys.executable, '--minimized'])


def autostart_enabled():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, kind = winreg.QueryValueEx(key, RUN_NAME)
            return kind == winreg.REG_SZ and value == autostart_command()
    except (FileNotFoundError, ValueError):
        return False


def set_autostart(enabled):
    import winreg
    if enabled:
        command = autostart_command()
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, RUN_NAME, 0, winreg.REG_SZ, command)
    else:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, RUN_NAME)
        except FileNotFoundError:
            pass


def parse_version(value):
    m = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)', value or '')
    if not m:
        raise ValueError('Expected a stable major.minor.patch version')
    return tuple(int(x) for x in m.groups())


def check_version(current, opener=urlopen):
    # User-initiated request only: no callsign, history, token or hardware data.
    request = Request(RELEASE_API, headers={'User-Agent':'D75Gateway/' + current,
                                            'Accept':'application/vnd.github+json'})
    with opener(request, timeout=10) as response:
        raw = response.read(65537)
    if len(raw) > 65536:
        raise ValueError('Unexpectedly large release response')
    data = json.loads(raw)
    tag = data.get('tag_name')
    if data.get('draft') or data.get('prerelease'):
        raise ValueError('No stable published release found')
    return tag, parse_version(tag) > parse_version(current)
