[简体中文](testing.md) | **English**

# Testing and release

## Local regression (no hardware)

```bash
python3 -m tests.run_offline
node --check d75gateway/web/assets/dashboard.js
```

The runner creates temporary synthetic AMBE bytes, runs the 56 gateway tests for each English language, runs the voice builder self-test, and executes the standalone preview, resource, v0.8, RC2, Windows and v0.8.1 history/default-resource tests. Synthetic bytes are not real speech and must not be played on a radio. Tests use no public reflector or live TTS. HTTP failover tests use controlled responses, not a public host download service.

The installed self-test entry point can also validate actual English assets:

```bash
python3 -m d75gateway --callsign N0CALL --audio-dir /usr/local/etc/ircddbgateway --language en_US --self-test
python3 -m d75gateway --callsign N0CALL --audio-dir /usr/local/etc/ircddbgateway --language en_GB --self-test
```

| Gateway test group | Tests per English bank |
|---|---:|
| Local MMDVM / Echo | 9 |
| REF / DPlus | 11 |
| Multiple protocols | 13 |
| Automatic recovery | 13 |
| Web / HTTP | 10 |
| Total | 56 |

`--self-test` uses assertions. Do not run tests with `python -O`.

## Hardware and network regression

1. Start on Pi-Star or WSL with the existing working voice banks and host lists. Begin in listen-only mode.
2. Verify startup announcements, Echo, Info and Unlink. Check REF, XRF, DCS and XLX reception.
3. On authorized reflectors, enable TX and test two-way voice; verify read-only restrictions and local announcement isolation.
4. Test Bluetooth and network interruptions, recovery, persisted link intent and explicit unlink across a restart.
5. Verify both dashboard languages, authentication, saved settings, favorites and link/unlink. Playback should not preempt an active call.
6. Test real Mandarin assets, fallback to English, preview and compact timing. Synthetic tests cannot validate speech quality.
7. Test live host downloads with a writable backup copy of the host directory. Verify source reporting, fallback, custom overrides, per-prefix counts and failure handling. Check that a partial usable catalog starts without synchronous download, and that a refresh does not interrupt an active session. Test the manual-only interval and fully offline mode separately.
8. Stop the gateway and restore any previously active service only if needed. Never run two gateways against the same radio.

## Git and release

Use a focused branch per feature. Run offline regression before committing. Add tests and document any compatibility impact of protocol, voice timing, state schema or HTTP API changes. Maintain paired Chinese and English documentation and release notes; localized interface and voice strings remain supported.

GitHub Actions runs synthetic fixtures and a JavaScript syntax check. The local release checks are not a hosted CI run. Grammar compatibility with Python 3.7 does not establish actual runtime compatibility on Python 3.7 or ARM32. Public host download access, radio tests and regenerated speech quality must be verified independently of the offline test suite.

## Native Windows preview

`tests.windows_native` covers single-provider readiness, radio locking, safe launcher defaults and speech-free behavior. Run the `Native Windows executable` Actions workflow to run the complete tests on Windows, build the one-file executable and install and smoke-test both bundled English speech banks from the frozen app. A successful hosted build still does not establish physical Bluetooth connectivity or real voice timing. Follow [Windows hardware validation](windows.en.md).

## v0.8.1 validation

Validate the bundled defaults with `python -m d75gateway.resource_setup --install-defaults --data-dir /path/to/test-data` and `--check`. Use a new empty data directory and `--hosts-offline` on first physical startup to verify no download is required for a listed target. The offline history tests cover real session hooks with synthetic frames, persistence across reopen, filtered queries, retention, queue failure behavior, authenticated HTTP and exports. Test real network RX/TX, local Echo exclusion, disconnects, filtered statistics and export after reboot. Verify `--no-history` does not create a history database. Windows artifact build and physical tests are separate prerequisites.

## v0.8.2 validation

`tests.v082` covers configuration and legacy migration, real loopback HTTP authentication, one-use launch tickets, lifecycle transitions using simulated radio sockets, stopped history access, logging/monitoring and sequence diagnostics. The Windows timing regression also exercises 3,000 frames. Run `node --check d75gateway/web/assets/management.js` and the existing dashboard syntax check. Test on a fresh Windows user profile: first-run setup, invalid input, explicit TX opt-in, saved settings, start/stop/start, tray hide/restore/exit, logs, paired-device selection, duplicate-instance rejection, and reconnect. Verify a sustained receive stream and check for buffer overruns; compare with the prior hotfix. Test the same controls in both UI languages. Verify all original radio and history functions on physical hardware; offline tests do not certify a frozen Windows build or browser rendering.

## Version 0.8.3 additional regression and hardware checks

Run `python -m tests.run_offline` and `node --check d75gateway/web/assets/operations.js` in addition to the other JavaScript checks. The new tests cover task state transitions, matching ACK/refusal, queued expiration, overlapping link commands, exact local playback completion/cancellation, failure cleanup, catalog application, stopped-instance edits, private HTTP status, no-console standard streams and mocked release version lookup.

On native Windows, build both executables. The build checks the PE subsystem (2 for GUI, 3 for console), then waits for an actual windowed `--gui-check` smoke process. The maintainer should launch the GUI from Explorer and Windows Terminal, close the terminal while receiving a long stream, hide/restore the tray, stop/start without losing Web management, and explicitly exit. Verify the CLI still prints diagnostics, the optional login startup can be disabled, and the update check does not install anything. Test task updates while queued behind a real QSO, refusal, interruption, multiple concurrent browser operations, and host edits during active traffic.


## Version 0.8.4 regression and UI checks

```bash
python3 -m tests.run_offline
node tests/favorites_ui.js
node --check d75gateway/web/assets/i18n.js
node --check d75gateway/web/assets/favorites.js
```

The new Python tests exercise ordered settings persistence, stale-client conflict rejection, full-size authenticated favorite updates, successful-link history counts and UTC ADIF output. The Node checks exercise immutable display sorts, scoped moves, ordered imports, in-place edits and density preference. No npm dependency is needed. For optional real Chromium rendering with synthetic API responses, install Playwright in a development environment and run `python -m tests.browser_v084 --browser /path/to/chromium`. This does not test the live radio or live browser-to-gateway HTTP link; Python HTTP tests cover the latter API contract independently.

Manually test the real authenticated dashboard at desktop and phone widths. Verify that dragging, top/up/down/bottom buttons, filtering and switching sort modes do not lose the saved order; refresh and restart the application; export and re-import the favorites array. Verify startup and stopped-state controls, both UI languages, all four voice options, task results, the Windows GUI/CLI split and sustained 20 ms receive pacing. Verify ADIF fields against your logbook import behavior, without submitting synthetic or receive-only records as confirmed QSOs.


## Version 0.8.5 checks

```bash
node tests/reflector_combo_ui.js
node tests/diagnostics_ui.js
# Optional development dependency: Playwright + Chromium. No radio needed.
python -m tests.browser_v085 --browser /path/to/chromium
```

The offline Python tests exercise real authenticated loopback catalog requests, same-size catalog changes and pagination. The optional Chromium test renders actual bundled assets with synthetic HTTP replies to check all three pickers, rapid typing, stale replies, module selection, keyboard interaction, manual input, catalog updates and mobile width. Physical Bluetooth, live reflectors and Windows frozen executables require separate validation.

## Version 0.8.6 checks

Run `python -m unittest tests.v086` and optionally `python -m tests.browser_v086 --browser /path/to/chromium`. Test fresh setup, legacy preferences, authenticated writes, failed writes, rapid switching and a full application restart. The injectable transport test uses a non-selectable synthetic stream over a socketpair, not Android or Bluetooth hardware. The desktop connection, 50 ms header gap and 20 ms cadence need physical regression. Run `python scripts/check_docs.py` to validate paired documents and relative links.

## Version 0.8.7 checks

Run `python -m unittest tests.v087` and optionally `python -m tests.browser_v087 --browser /path/to/chromium`. Cover live RX/TX/idle, suffix, detached snapshots, timeouts/overrun, invalid module and duplicate frames, disabled history, simulated native partial reads, UDP readiness, cancellation/EOF/errors and local Echo through the shared runner. Chromium uses synthetic API responses. See [Android build and physical checks](android.en.md).

## Version 0.8.8 checks

- `python -m unittest tests.v088`: simulated bridge and actual loopback API verify view reattachment, single-use tickets, running radio retained while reopening, and handle invalidation on service stop.
- `python -m tests.browser_v088 --browser /path/to/chromium`: 16 combinations of 1366/1024/390/320 px, Chinese/English and compact/comfortable. Compare actual module/control geometry through task additions/completion/expiry, RX/TX/idle, errors and overlay details; verify the export message contract (not native Android).
- Device acceptance: build APK, grant Bluetooth/notification permissions, configure with TX off initially. Switch apps, lock for 5/30/60 minutes, verify RX and reopening, then authorized TX, local Echo, continuous audio, Bluetooth disconnect, notification Stop, Web Stop vs native Stop. Check duplicate start, permission denial, OS force-stop and no automatic TX on reopening.
- Test config/favorite/Hosts JSON import/export, history and diagnostics exports, cancellation, UTF-8 and the 4 MiB export limit. Document picker must not stop the service. Measure battery use and OEM restrictions. Simulation does not substitute for APK/device acceptance.

## v0.8.9

`python -m unittest tests.v089` · `python -m tests.browser_v089` · [Demo and RX acceptance](demo.en.md)
