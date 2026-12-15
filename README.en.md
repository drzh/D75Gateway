[简体中文](README.md) | **English**

# D75Gateway

**Version 0.9.1** | Windows x64, Linux, Raspberry Pi, Android ARM64, WSL2 | [Project repository](https://github.com/drzh/D75Gateway)

## 0.9.1 - Local decoder deployment and launcher fixes

- Reuse approved mbelib-neo 2.2.0 installations with [local setup and persistent selection](docs/decoder.en.md).
- Reopen the same offline Demo with a fresh browser ticket; Windows launcher and tray follow the selected language.
- Opt-in local Android APK packaging; public release checks reject decoder binaries. Linux installer diagnoses missing build dependencies.
- Maintainer verified real RX monitoring on all three platforms with v0.9.0; v0.9.1 requires new device acceptance.

[v0.9.1 release notes](docs/release-notes-v0.9.1.en.md)

## 0.9.0 — Cross-platform release preparation

- [Linux deployment and systemd user service](docs/deployment.en.md); standard Linux only, no Pi-Star installation support.
- Independent Demo launch in the Windows GUI and actual authenticated HTTP smoke tests in both executables.
- Coordinated Android/Windows tag builds, APK certificate verification and a draft release with checksums.
- [Optional local decoder build and ABI checker](docs/decoder.en.md); no vocoder library bundled.

[v0.9.0 release notes](docs/release-notes-v0.9.0.en.md). The maintainer subsequently confirmed real RX monitoring on Windows, WSL and Android with v0.9.0; other release gates remain.

## 0.8.9 — Offline demo and optional RX monitoring

- Run `python -m d75gateway --demo` or `D75Gateway.exe --demo`. In-memory radio and reflector transports reuse session logic, tasks and the Dashboard. The demo uses loopback only and never opens Bluetooth or a live reflector.
- Eleven scenarios, a stepped clock, authenticated v1 API, stable selectors and Playwright regression with optional silent WebM capture. See the [demo and monitoring guide](docs/demo.en.md).
- Bilingual RX monitor with independent volume, off by default. Browsers use Web Audio and Android uses service-owned AudioTrack. Real speech requires a separately installed compatible decoder. The demo uses a test tone.
- Android version code 809 retains the foreground service and adds route recovery, battery settings and optional stable signing. The maintainer verified Home-screen Bluetooth continuity on v0.8.8. See [Android](docs/android.en.md).

[v0.8.9 release notes](docs/release-notes-v0.8.9.en.md)

A lightweight D-STAR Bluetooth gateway for the Kenwood TH-D75. It runs on Linux with Python 3.7+ and a Bluetooth controller supporting classic RFCOMM. The core gateway uses only the Python standard library.

D75Gateway supports Raspberry Pi OS and Linux under Windows Subsystem for Linux (WSL2) with USB Bluetooth passthrough. The project owner reports that RC2 passed the existing hardware checks. The native Windows 10/11 x64 preview includes a self-contained executable build workflow; The maintainer reports successful native RFCOMM and uninterrupted receive audio with the 0.8.1 timing hotfix. The maintainer confirmed v0.9.0 real RX monitoring on Windows, WSL and Android; v0.9.1 requires fresh validation. macOS is unsupported.

## Features

- REF (DPlus), XRF (DExtra), DCS, and XLX via DCS or DExtra.
- Local Echo, Info, link/unlink announcements, Bluetooth and network recovery.
- Optional persistent link intent, including explicit unlink and server refusal handling.
- English and Simplified Chinese web dashboard, favorites, and independent voice settings.
- Local SQLite QSO metadata and reflector link history, persistent Last Heard, search, rolling statistics, CSV/JSON export and configurable retention.
- Bundled English and Mandarin voice pairs and an initial reflector catalog; no first-run resource download is needed for a known target.
- Optional Mandarin AMBE generation, compact token spacing, whole-identifier clips and local voice preview.
- Managed HTTPS reflector host lists, configurable fallback sources, local overrides, background refresh and status reporting.

- Native Windows launcher, optional tray, independent Web setup and lifecycle control, private saved configuration and local rotating logs.
- Background system monitoring and observed voice-frame and buffer metrics, without changing protocol timing.

## Native Windows executable

See [native Windows setup and build](docs/windows.en.md). The Windows CI workflow is designed to produce a standalone windowed `D75Gateway.exe` and console `D75Gateway-CLI.exe` without requiring WSL or a separately installed Python on the end-user PC. The portable launcher stores private files in `%LOCALAPPDATA%\D75Gateway`. The first launch copies the bundled voice banks and host tables into the writable user directory without replacing existing data. Speech-free operation is still available with `--allow-no-audio` if no bank is present. A Windows Bluetooth Classic adapter remains necessary. The native Windows preview is loopback-only. Double-click `D75Gateway.exe` to open the launcher without a console. Use `D75Gateway-CLI.exe` for command-line diagnostics. On first use, configure the station in the browser, then start the gateway. The dashboard remains accessible while the radio is stopped. See the [launcher guide](docs/windows-launcher.en.md). The bundled tray libraries do not need separate installation.

## Quick start

Clone the repository and run from its root. If you downloaded a source archive instead, extract it and enter the `D75Gateway` directory. Installation with pip is optional.

```bash
git clone https://github.com/drzh/D75Gateway.git
cd D75Gateway
```

```bash
python3 -m d75gateway.resource_setup --install-defaults
python3 -m d75gateway --help
python3 -m tests.run_offline
```

The archive includes four default AMBE voice pairs and three host tables with upstream baselines. The gateway seeds missing defaults automatically at startup; no TTS, codec, Pi-Star import or first-run HTTP download is required for the supplied catalog. Existing local data is never replaced by the seed. Validate it with:

```bash
python3 -m d75gateway.resource_setup --check
python3 -m d75gateway --callsign N0CALL --self-test
```

Use `--hosts-from DIR` and `--audio-from DIR` to import from explicit locations, or `--download-missing` to fetch missing host lists if the configured sources are reachable. See [runtime resources](docs/resources.en.md) and [managed host lists](docs/hosts.en.md). `N0CALL` and the MAC address below are placeholders; use your own authorized amateur radio callsign and radio address. The legacy `d75_web_gateway.py` entry point still works when deployed alongside the complete `d75gateway/` package.

For a writable development environment, optional installation is available:

```bash
python3 -m pip install .
d75gateway --help
```

## Run on Linux / Raspberry Pi OS

Pair the TH-D75 with Linux and select Bluetooth Reflector Terminal Mode. Stop any other gateway using the radio, including D75Link if it is installed and active. Do not run two gateways against the same Bluetooth radio. The program does not install or manage system services.

The following starts in listen-only mode. Add `--enable-tx` only after verifying reception and when authorized to transmit.

```bash
sudo python3 -m d75gateway \
  --callsign N0CALL \
  --address 00:11:22:33:44:55 \
  --reflector REF030C \
  --language en_US \
  --state-file /tmp/d75gateway-state.json \
  --network --run
```

The initial reflector must resolve from the seeded/local host catalog or a successful bootstrap download. A usable partial local catalog can start without waiting for HTTP downloads; any missing tables are refreshed in the background when enabled. To run without any host download attempts, add `--hosts-offline` (local host records are still required in network mode). The gateway accepts an explicitly absent D75Link systemd unit but refuses Bluetooth startup if the old service is running or its state cannot be established.

For Windows WSL setup, see [WSL installation](docs/wsl.en.md).

### Managed Web setup (optional)

The same Web configuration and lifecycle manager runs without a desktop GUI on Linux and WSL:

```bash
python3 -m d75gateway --web-ui --data-dir "$HOME/.local/share/d75gateway"
```

Use a private writable directory and sufficient Bluetooth permissions. Open the printed loopback URL, enter the access token from the printed file path, and configure your station. The new directory is seeded with defaults; copy existing private configuration or resources deliberately if migrating. See [configuration](docs/configuration.en.md) and [monitoring](docs/monitoring.en.md). Existing CLI workflows are unchanged.

### Direct CLI Web dashboard

Create a private access token before starting the gateway:

```bash
sudo bash -c 'umask 077; test -s /tmp/d75gateway-web.token || python3 -c "import secrets; print(secrets.token_urlsafe(32))" > /tmp/d75gateway-web.token; chmod 600 /tmp/d75gateway-web.token'
```

Append these arguments to the previous gateway command:

```bash
--web --web-bind 127.0.0.1 --web-port 8765 \
--web-language en_US \
--web-token-file /tmp/d75gateway-web.token \
--web-settings-file /tmp/d75gateway-web.json
```

For a remote Linux host, create an SSH tunnel with `ssh -L 8765:127.0.0.1:8765 user@HOST` and open `http://127.0.0.1:8765`. Retrieve the token with `sudo cat /tmp/d75gateway-web.token`. WSL normally provides localhost forwarding to the Windows browser. You can explicitly bind to `0.0.0.0` for trusted LAN access, but the server uses unencrypted HTTP. Do not expose its port to the public internet. There is no remote PTT feature.

The dashboard can switch between English and Simplified Chinese independently of voice language. It also shows the host catalog by reflector prefix and the refresh source, status, and last successful refresh. Change the refresh interval for the current process or trigger a manual refresh when enabled.

`/tmp` is suitable only for testing; files may be lost after reboot. For lasting deployments, put your data directory, state, token and settings in private, writable persistent paths. The gateway never remounts the system.

## Persistent QSO history

Network mode records completed accepted RX/TX streams and reflector link events in `DATA_DIR/history.sqlite3` by default. The dashboard supports callsign, reflector, direction and date filters, persistent Last Heard, 1/7/30-day rolling statistics and CSV/JSON exports. The radio loop performs no SQL or disk writes for history. The history is local-only and contains metadata, not audio or slow-data payloads. The default retention is 90 days; set `--history-days 30`, `--history-days 0` (unlimited), `--history-file /path/to/history.sqlite3` or `--no-history` for privacy. See [history and privacy](docs/history.en.md).

## Voice banks

The default gateway voice uses existing English AMBE assets. A missing or invalid optional Mandarin bank falls back to English. The v0.8 voice generation tool supports trimming outer silence and pre-generating favorite reflector identifiers. Existing voice banks remain compatible; there is no need to regenerate v0.8 banks when upgrading to v0.8.3. See [voice bank generation](docs/voice.en.md).

## Managed host lists

The private internal directory defaults to background refresh every 24 hours. The updater tries Pi-Star and the publicly documented PA7LIM/BlueDV host-list endpoint in order, using the next source if a request fails or a response is invalid. Source availability is not guaranteed. Configure your own authorized HTTPS sources with repeatable `--hosts-source` arguments. Validated local data stays available if a refresh fails. For manual maintenance with the gateway stopped:

```bash
python3 -m d75gateway.host_update --missing-only
python3 -m d75gateway.host_update
```

Use `--hosts-update-hours 0` for manual-only updates (and initial bootstrap when necessary) or `--hosts-offline` to prevent all startup, automatic and web-initiated downloads. Explicit external host directories are not refreshed by default. See [refresh policy and local overrides](docs/hosts.en.md).

## Development and release

- [Architecture and module boundaries](docs/architecture.en.md)
- [Testing and release procedure](docs/testing.en.md)
- [Contributing](CONTRIBUTING.en.md)
- [Repository instructions](AGENTS.en.md)
- [Protocol references and licensing](NOTICE.en.md)
- [Changelog](CHANGELOG.en.md)

Repository documentation is maintained in both Simplified Chinese (default) and English. Update both versions together. Code identifiers, command flags and protocol names remain unchanged.

The repository excludes private radio captures, operator-specific callsign and MAC configuration, access tokens, D75Link binaries, private runtime databases, mutable host snapshots, generated voice work files and optional TTS/codec binaries. The maintainer-supplied default voice and host assets are included under `resources/defaults/`; redistribution authorization is not independently verified. A project-wide license has not yet been selected. Public visibility alone does not grant an open-source license; review source provenance and third-party rights before public redistribution or adding a license. See [NOTICE.md](NOTICE.en.md).

## Version 0.8.3 highlights

- Background task feedback is correlated by unique ID. A link is completed only after the matching server authentication or ACK; a preview completes after the local playback frames are sent. The task panel distinguishes failure, cancellation and timeout from a queued request.
- Search and page through reflector names by protocol, select a module, manage grouped favorites, and quickly reconnect to recently confirmed targets.
- Manage explicit per-name host overrides without rewriting the downloaded or bundled tables. Import/export favorites and overrides as JSON. See [Hosts](docs/hosts.en.md) and [task feedback](docs/tasks.en.md).
- The Windows GUI uses the GUI PE subsystem; a separate CLI executable preserves diagnostic output. Login autostart is opt-in and update checks are manual.
- A matching version tag builds the Windows package and wheel, generates checksums, and creates a draft release for maintainer review. See [release automation](docs/release.en.md).

See [release notes](docs/release-notes-v0.8.3.en.md) for the scope and known validation limits.


## Version 0.8.4 highlights

- The responsive compact dashboard uses the available desktop width and a denser layout on all six pages. Use the density selector beside the language selector to switch to Comfortable; the preference is saved in the current browser.
- The default Favorites sort is Manual. Drag a reflector or use move-to-top, up, down and move-to-bottom controls. The ordered list is saved with the existing Web settings, and survives restart, export and import. Filter by group to reorder only that group's slots. Clear the text filter before moving items. Automatic display sorts never replace the manual order.
- Favorites can be sorted by name, recent link time, recorded successful link count or protocol. Counts are limited to retained local history; there is no external telemetry. When history is unavailable, usage sorting retains the manual order for equally ranked entries.
- Export received stream observations as ADIF (`.adi`) with UTC timestamps, DIGITALVOICE/DSTAR and SWL marking. They are not confirmed two-way QSOs. CSV/JSON retain RX and TX metadata. See [history](docs/history.en.md).
- English and Simplified Chinese translations are centralized in `web/assets/i18n.js`; runtime language and voice choices are unchanged.

See [dashboard guide](docs/dashboard.en.md) and [v0.8.4 release notes](docs/release-notes-v0.8.4.en.md). The Windows and protocol layers, timing fix, bundled resources and local management security are preserved.


## Version 0.8.5 highlights

- Type a reflector directly or use the editable dropdown on the dashboard, Favorites form and startup configuration. Suggestions filter case-insensitively as you type; partial names, numeric substrings and full targets with module letters are supported. Favorites and recent successful links appear before paged current Hosts matches. Selecting a suggestion fills the field only; use Link, Add or Save explicitly.
- Choose a module from A–Z in the dropdown. Catalog entries do not establish that a reflector or a module is online. Unlisted full targets can still be entered manually and use the existing resolver and validation path.
- The dropdown refreshes when the runtime Hosts catalog changes, even if the number of entries stays the same. Older search responses cannot replace newer results.
- System provides browser-local recent buffer/jitter charts, passive Bluetooth guidance and an allowlisted diagnostic JSON export. No credentials, callsigns, addresses, free-form logs or history records are exported. No external telemetry or new runtime dependencies.

See [dashboard guide](docs/dashboard.en.md), [monitoring](docs/monitoring.en.md) and [v0.8.5 release notes](docs/release-notes-v0.8.5.en.md).

## Version 0.8.8 highlights

- Stable task toolbar, overlay details, fixed live-station geometry and reserved status/error lines prevent ordinary polling from shifting the Overview controls.
- Android Beta moves ownership to a connectedDevice foreground service, with notification actions and fresh view tickets, and introduces system document picker import/export. Background operation remains a physical acceptance target.
- Both Android hotfixes are included. See [v0.8.8 release notes](docs/release-notes-v0.8.8.en.md) and [Android Beta](docs/android.en.md).

## Version 0.8.7 highlights

- The Overview shows the accepted current D-STAR speaker, MY2 suffix, RX/TX/idle, stream start and elapsed time, accepted voice frames, reflector, destination and routing. It works with persistent history disabled and clears on stream termination/loss. Local Echo/announcements are not network conversations.
- Android Preview source and an ARM64 debug APK build workflow use Kotlin, Chaquopy 17.2 and embedded Python 3.13 on Android 10+. A local WebView reuses the existing dashboard. This foreground-only preview requires explicit start and still needs an actual build and physical TH-D75 validation.
- See [v0.8.7 release notes](docs/release-notes-v0.8.7.en.md) and [Android Preview](docs/android.en.md).

## Version 0.8.6 highlights

- Both language options are always visible. A fresh installation defaults to Simplified Chinese; a valid saved preference is retained on upgrade. The managed application stores the choice independently of station and voice preferences in `ui-language.json`, including before station setup. Direct CLI Web mode defaults to `DATA_DIR/web.json` for saved Web settings.
- Documentation and release notes are bilingual, with reciprocal language links.
- The radio runner accepts an injectable transport; the desktop backend still uses native RFCOMM channel 2 and the validated Windows timing path. At v0.8.6 Android was a roadmap target, not a supported APK. See [Android roadmap](docs/android.en.md).

See the [v0.8.6 release notes](docs/release-notes-v0.8.6.en.md).
