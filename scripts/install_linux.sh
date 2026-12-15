#!/usr/bin/env bash
# Per-user installation for standard Linux distributions, not appliance firmware.
set -euo pipefail
umask 077
root="$(cd -- "$(dirname -- "$0")/.." && pwd)"
service=1; enable=0; start=0; wheel=""; build_python=python3; install_build_deps=0
usage() { echo 'Usage: bash scripts/install_linux.sh [--wheel FILE | --build-python PATH | --install-build-deps] [--no-service | --enable [--start] | --start]'; }
while (( $# )); do
    case "$1" in
        --wheel) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; wheel="$(realpath -- "$2")"; shift 2;;
        --build-python) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; build_python="$2"; shift 2;;
        --install-build-deps) install_build_deps=1; shift;;
        --no-service) service=0; shift;;
        --enable) enable=1; shift;;
        --start) start=1; shift;;
        --help|-h) usage; exit 0;;
        *) usage >&2; exit 2;;
    esac
done
[[ $(uname -s) == Linux && $EUID != 0 ]] || { echo 'Run as a normal Linux user, not root.' >&2; exit 1; }
if (( !service && (enable || start) )); then usage >&2; exit 2; fi
# Fixed home-relative paths agree with the systemd unit. Mutable data is never
# inside the virtualenv and never copied from the source tree.
app="$HOME/.local/share/d75gateway-app"
data="$HOME/.local/share/d75gateway"
unitdir="$HOME/.config/systemd/user"
mkdir -p -- "$app/releases" "$data"
exec 9>"$app/install.lock"
flock -n 9 || { echo 'Another installer is running.' >&2; exit 1; }
if command -v systemctl >/dev/null && systemctl --user is-active --quiet d75gateway.service 2>/dev/null; then
    echo 'Stop d75gateway.service before upgrading: systemctl --user stop d75gateway' >&2; exit 1
fi
if (( service )); then
    systemctl --user show-environment >/dev/null || { echo 'No user systemd manager; retry with --no-service.' >&2; exit 1; }
    if [[ -e "$unitdir/d75gateway.service" ]] && ! cmp -s "$unitdir/d75gateway.service" "$root/scripts/d75gateway.service"; then
        echo 'Existing custom unit differs. Back it up and reconcile it before installation.' >&2; exit 1
    fi
fi
version="$(cd "$root" && python3 -c 'from d75gateway import __version__; print(__version__)')"
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo 'Invalid source version' >&2; exit 1; }
# Build in a fresh final location: virtual environments must not be relocated.
release="$(mktemp -d "$app/releases/$version.XXXXXXXX")"
work="$(mktemp -d)"
keep=0
cleanup() { rm -rf -- "$work"; if (( !keep )); then rm -rf -- "$release"; fi; }
trap cleanup EXIT
if [[ -z "$wheel" ]]; then
    if (( install_build_deps )); then
        # Explicit opt-in: a temporary build environment, never system packages.
        python3 -m venv "$work/build-venv"
        build_python="$work/build-venv/bin/python"
        "$build_python" -m pip install "setuptools>=61" wheel
    fi
    if ! "$build_python" -c 'import pip, setuptools, wheel; assert int(setuptools.__version__.split(".")[0]) >= 61'; then
        echo "Missing build dependencies. Use --wheel with the matching release wheel, --build-python with a prepared venv, or explicitly allow --install-build-deps (network)." >&2
        exit 1
    fi
    (cd "$root" && "$build_python" -m pip wheel --no-deps --no-build-isolation --no-index --wheel-dir "$work" .)
    wheel="$work/d75gateway-$version-py3-none-any.whl"
fi
[[ -f "$wheel" && $(basename "$wheel") == "d75gateway-$version-py3-none-any.whl" ]] || { echo 'Wheel must match this source version.' >&2; exit 1; }
python3 -m venv "$release/venv"
"$release/venv/bin/python" -m pip install --no-deps --no-index "$wheel"
(cd "$work" && "$release/venv/bin/python" -I -c 'from d75gateway import __version__; import sys; assert __version__ == sys.argv[1]; from d75gateway.resource_setup import BUNDLED_DIR; assert (BUNDLED_DIR / "audio/en_US.ambe").is_file()' "$version")
(cd "$work" && "$release/venv/bin/python" -I -m d75gateway --demo --help >/dev/null)
# Publish the verified environment with one atomic rename; retain older releases.
python3 - "$app" "$release" <<'PY'
import os, sys, tempfile
from pathlib import Path
app, release = map(Path, sys.argv[1:])
with tempfile.TemporaryDirectory(dir=str(app)) as temp:
    link = Path(temp) / 'current'
    link.symlink_to(release, target_is_directory=True)
    os.replace(str(link), str(app / 'current'))
PY
keep=1
if (( service )); then
    mkdir -p -- "$unitdir"
    install -m 0644 "$root/scripts/d75gateway.service" "$unitdir/d75gateway.service"
    systemctl --user daemon-reload
    if (( enable )); then systemctl --user enable d75gateway.service; fi
    if (( start )); then systemctl --user start d75gateway.service; fi
fi
printf 'Installed D75Gateway %s\nRuntime data: %s\n' "$version" "$data"
printf 'Manual start: "%s/current/venv/bin/python" -m d75gateway --web-ui --data-dir "%s"\n' "$app" "$data"
echo 'Dashboard: http://127.0.0.1:8765/ (token in runtime data/web.token after startup)'
