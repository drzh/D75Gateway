[简体中文](deployment.md) | **English**

# Independent Linux / Raspberry Pi deployment

Use a conventional Debian, Ubuntu, Raspberry Pi OS (ARM32/ARM64) or systemd-enabled WSL installation with Python 3.9+, Classic RFCOMM and an available adapter. Legacy Python grammar checks do not establish support on every older distribution. Pi-Star installation is not supported or modified. Install as a normal user, not root.

## Install

Extract this source archive and preferably use the matching built wheel to avoid Python dependency downloads:

```bash
sudo apt install python3-venv python3-pip python3-setuptools python3-wheel bluetooth util-linux
bash scripts/install_linux.sh --wheel /path/to/d75gateway-0.9.1-py3-none-any.whl
```

Omit `--wheel` to build from local source with already installed compatible build tools; otherwise use the release wheel. Installation does not enable or start the service by default. Use `--no-service` for hosts without a user systemd manager. Explicit `--enable` enables login startup; `--start` starts management now.

| Path | Purpose |
|---|---|
| `~/.local/share/d75gateway-app/releases/` | Versioned isolated environments |
| `~/.local/share/d75gateway-app/current` | Active environment symlink |
| `~/.local/share/d75gateway/` | Private mutable settings, Hosts, audio, logs and history |
| `~/.config/systemd/user/d75gateway.service` | User service |

## First run

```bash
systemctl --user start d75gateway
systemctl --user status d75gateway
cat ~/.local/share/d75gateway/web.token
```

Open `http://127.0.0.1:8765/` on the host and sign in with the private token. Pair the radio and configure station details under Settings. Begin with TX disabled. An unconfigured installation starts management only; radio startup on subsequent service starts requires the saved auto-connect preference. TX still requires explicit permission. No-hardware demo:

```bash
~/.local/share/d75gateway-app/current/venv/bin/python -m d75gateway --demo --port 0 --demo-profile qso
```

For a remote Pi, use an SSH tunnel rather than exposing the dashboard:

```bash
ssh -L 8765:127.0.0.1:8765 USER@PI_ADDRESS
```

## Unattended operation and logs

```bash
systemctl --user enable d75gateway
loginctl enable-linger "$USER"
systemctl --user start d75gateway
journalctl --user -u d75gateway -f
```

Linger may need administrator approval and permits service operation without an interactive login. Confirm radio permissions and settings first. Stop with `systemctl --user stop d75gateway` and disable startup with `systemctl --user disable d75gateway`. systemd restarts failures; Dashboard Stop Gateway stops only the radio worker. Without systemd, start manually:

```bash
~/.local/share/d75gateway-app/current/venv/bin/python -m d75gateway --web-ui --data-dir ~/.local/share/d75gateway
```

## Upgrade and rollback

Stop the service and manual instances using the same data directory, back up runtime data, then run the newer installer. A verified new environment is activated atomically; older ones remain available. If the old installation used a different `--data-dir`, stop it first and migrate needed files manually. No automatic migration of old package directories. To roll back, stop the service and restore the current symlink to a selected previous release, then restart. User drop-ins are preserved; the installer refuses to overwrite a differing main unit. Disable/stop before removing the application, and separately decide whether to remove private data.

Physical systemd startup, Pi Bluetooth permissions, boot and extended radio operation need device validation. See [optional decoder](decoder.en.md) and [release workflow](release.en.md).

## Build dependency preflight (v0.9.1)

Prefer `--wheel` for an offline upgrade. If building from source, provide `--build-python /path/to/venv/bin/python` with setuptools >=61, wheel and pip. Alternatively explicitly opt in to `--install-build-deps` to install build dependencies in a temporary isolated virtualenv (network required). No global pip changes. [Local decoder setup](decoder.en.md).
