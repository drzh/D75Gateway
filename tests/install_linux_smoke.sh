#!/usr/bin/env bash
# Test a wheel as a normal user with an isolated HOME; never start a radio.
set -euo pipefail
root="$(cd -- "$(dirname -- "$0")/.." && pwd)"
wheel="$(realpath -- "$1")"
testhome="$(mktemp -d)"
trap 'rm -rf -- "$testhome"' EXIT
export HOME="$testhome"
bash "$root/scripts/install_linux.sh" --no-service --wheel "$wheel"
app="$HOME/.local/share/d75gateway-app"
data="$HOME/.local/share/d75gateway"
old="$(readlink "$app/current")"
printf 'preserve me\n' > "$data/user-marker"
bash "$root/scripts/install_linux.sh" --no-service --wheel "$wheel"
test "$(cat "$data/user-marker")" = 'preserve me'
test -x "$old/venv/bin/python"
test "$(readlink "$app/current")" != "$old"
cd "$HOME"
"$app/current/venv/bin/python" -I -m d75gateway --demo --demo-check
"$app/current/venv/bin/python" -I - "$data" <<'PY'
from http.client import HTTPConnection
from pathlib import Path
import json, socket, subprocess, sys, time
with socket.socket() as s:
    s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]
data = Path(sys.argv[1])
p = subprocess.Popen([sys.executable, '-I', '-m', 'd75gateway', '--web-ui', '--no-auto-start', '--data-dir', str(data), '--web-port', str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    deadline = time.monotonic()+15
    while time.monotonic() < deadline:
        assert p.poll() is None, 'Management process exited'
        try:
            token = (data/'web.token').read_text().strip()
            conn = HTTPConnection('127.0.0.1', port, timeout=1)
            try:
                conn.request('GET', '/api/config', headers={'Authorization':'Bearer '+token})
                reply = conn.getresponse()
                assert reply.status == 200
                cfg = json.loads(reply.read())
                assert not cfg['configured'] and cfg['phase'] == 'stopped', cfg
                break
            finally:
                conn.close()
        except (OSError, FileNotFoundError):
            time.sleep(.1)
    else: raise RuntimeError('Management server did not start')
finally:
    p.terminate()
    try: p.wait(timeout=15)
    except subprocess.TimeoutExpired: p.kill(); p.wait(); raise
assert p.returncode == 0, p.returncode
print('PASS: wheel install, upgrade preserves data, loopback management startup and shutdown')
PY
