[简体中文](architecture.md) | **English**

# Architecture

## Source layout

```text
D75Gateway/
├── d75gateway/
│   ├── __main__.py           # python -m d75gateway
│   ├── cli.py                # argument parsing, startup, self-tests
│   ├── runner.py             # Bluetooth socket, event loop, recovery
│   ├── platform_io.py        # platform locks, readiness and persistence
│   ├── windows_app.py        # native Windows executable launcher
│   ├── mmdvm.py              # frame parser, wire format, CRC, timing
│   ├── history.py            # queued SQLite QSO and link metadata
│   ├── audio.py              # AMBE banks, assembly, announcements
│   ├── resource_setup.py     # local asset import and validation
│   ├── resources/           # immutable defaults + ignored writable local data
│   ├── hosts.py              # host parsing and XLX transport selection
│   ├── host_update.py        # HTTPS sources, validation, background refresh
│   ├── state.py              # persistent link intent, atomic writes
│   ├── resolver.py           # bounded background DNS resolution
│   ├── protocols/
│   │   ├── dplus.py          # REF handshake, keepalives, DSVT packets
│   │   ├── legacy.py         # DExtra/DCS packets and XLX wire identity
│   │   ├── multi.py          # single UDP session, multiple transports
│   │   └── recovery.py       # DNS and network recovery
│   ├── sessions/
│   │   ├── local.py          # Echo, URCALL, timed audio playback
│   │   ├── reflector.py      # RefSession/MultiSession, voice bridging
│   │   └── recovery.py       # link intent and automatic recovery
│   ├── web/
│   │   ├── control.py        # snapshots, logs, settings, command queue
│   │   ├── session.py        # integration of web voice settings
│   │   ├── server.py         # HTTP, token authentication, API
│   │   └── assets/           # dashboard HTML, CSS and JavaScript
│   ├── voice_builder.py      # offline preparation of Mandarin AMBE banks
│   ├── voice_preview.py      # local radio preview of raw D-STAR frames
│   └── selftests/            # five groups of 56 installed self-tests
├── tests/run_offline.py      # offline CI entry point
├── d75_web_gateway.py        # compatibility wrapper
├── d75_build_chinese_voice.py # compatibility wrapper
├── pyproject.toml
├── .github/workflows/ci.yml
└── docs/
```

## Dependencies and data flow

```mermaid
flowchart TD
    CLI[CLI] --> Runner[runner.py]
    Runner --> Radio[Bluetooth RFCOMM channel 2]
    Runner --> RS[RecoverySession / WebSession]
    RS --> S[MultiSession / RefSession / Session]
    S --> M[MMDVM frames]
    S --> A[AMBE announcements]
    RS --> Store[LinkStateStore]
    RS --> L[RecoveryLink / MultiLink / DPlusLink]
    L --> DNS[AsyncIPv4Resolver]
    L --> P[DPlus / DExtra / DCS UDP]
    Runner --> HTTP[HTTP Server]
    HTTP --> W[WebControl: queue and snapshots]
    Runner --> W
    Runner --> Catalog[HostCatalog]
    Worker[HostUpdater] --> Catalog
    Worker --> Sources[HTTPS host sources]
    W --> Worker
```

- The runner owns the Bluetooth socket, event loop and current network session. HTTP request threads never send Bluetooth or UDP voice packets directly.
- `Session` implements local Echo, PTT priority, a 50 ms header gap and 20 ms voice pacing. Network session subclasses reuse it. Protocol classes do not depend on the web layer.
- `MultiLink` extends `DPlusLink` to retain the original v0.7 behavior. DExtra/DCS packet encoders live in `protocols/legacy.py`. A new transport abstraction would require its own regression pass rather than being an incidental refactor.
- `RecoveryLink` handles asynchronous DNS. `RecoverySession` manages persistent intent. Keep `desired` distinct from `last_confirmed`.
- `WebControl` uses a bounded command queue. The runner consumes link and playback commands when idle. `WebSession` reads independent voice settings. The server loads and inlines HTML/CSS/JS, preserving existing URLs, CSP and HTTP behavior. Restart after modifying assets.
- `HostUpdater` performs downloads, validation and writes in a background worker. The runner applies the new catalog snapshot without replacing the current network session. The dashboard reads status and may request a refresh or modify its in-process schedule. No HTTP or fsync is added to the radio stream loop.
- `audio.py` reads the four-byte `AMBE` signature, nine-byte voice frames and ASCII `.indx` files. TTS and encoding tools are independent of the gateway runtime.

## Where to make changes

| Task | Files |
|---|---|
| Bluetooth recovery and event loop | `runner.py` |
| Radio serial format or CRC | `mmdvm.py` |
| Echo and playback pacing | `sessions/local.py` |
| REF handshake, keepalive and packets | `protocols/dplus.py` |
| XRF/DCS packets and XLX identity | `protocols/legacy.py`, `protocols/multi.py` |
| Voice bridging and module isolation | `sessions/reflector.py` |
| Target resolution and host updates | `hosts.py`, `host_update.py` |
| DNS and connection recovery | `resolver.py`, `protocols/recovery.py`, `sessions/recovery.py` |
| Persistent link intent | `state.py` |
| Voice content, languages and generation | `audio.py`, `voice_builder.py` |
| Dashboard layout and localization | `web/assets/` |
| Dashboard API and authentication | `web/server.py`, `web/control.py` |
| Web voice settings integration | `web/session.py` |
| CLI arguments | `cli.py` |

The original self-tests are in `selftests/`, so `--self-test` remains available on deployed systems. CI does not need a real radio, speech bank or public reflector.

## Native Windows portability

The Windows preview reuses the same RFCOMM socket and session interfaces. Platform-specific locking, readiness and directory flushing live in `platform_io.py`. The Windows launcher selects per-user storage; the gateway protocol and voice scheduling are shared. Windows `select` calls are separated by socket to avoid mixing Winsock providers. See [native Windows setup](windows.en.md) for limitations and the executable build workflow.

The optional persistent history observer is attached to each recovery session. It tracks accepted RX/TX streams and link-state transitions in memory. A bounded queue hands finished metadata to one SQLite writer thread; HTTP workers query separate read-only connections. Retention and disk failures do not modify the session state machine. See [history](history.en.md).

## Managed application (v0.8.2)

`managed_app` owns the loopback HTTP server and per-data-directory lock; `controller` owns configuration, lifecycle, monitoring and log delivery. Tk and Web clients call the same controller. The controller starts the existing CLI/runner in a radio worker and publishes the active WebControl; when stopped it exposes a resource-backed, read-only history view. Radio/session/protocol ownership remains in the worker. `network_metrics` publishes bounded snapshots from the worker, while `monitoring` and rotating log writes run separately. No native GUI library is imported by headless gateway operation.

## Version 0.8.3 management additions

`tasks.TaskBook` retains a bounded in-memory registry shared by the managed controller and attached WebControl. Queue application and protocol acknowledgement are distinct. Host worker callbacks report completion only after the runner applies the new catalog. Local playback tracks the exact queued frame list and EOT delivery. The management UI updates per-ID task rows through authenticated status polling. Task feedback is not a new protocol and never modifies the existing voice scheduling code. `host_overrides` stores an explicit JSON overlay under the runtime host directory, sharing the update lock; default data remains unchanged. The GUI bootloader is distinct from the console bootloader; `launcher.windowed_entry` provides safe standard streams and early error reporting.


## Version 0.8.4 presentation and ordering

The HTTP server inlines `i18n.js` before the views. `favorites.js` controls the display order and mutations of the existing schema-1 favorites array, so no database migration or station configuration rewrite is required. Manual moves retain the original entries and group membership. The authenticated settings API accepts an optional `favorites_expected` snapshot with a `favorites` update; comparison and persistence are serialized under the settings lock. Browser-local density and sort preferences never change the radio worker. `HistoryStore.favorite_activity` counts only retained successful link events for a bounded list of targets. ADIF serialization is a read-side transformation, not a new radio event or QSO detector.


## Version 0.8.5 reflector selection and diagnostics

`reflector_combo.js` is inlined before `management.js` and reuses the authenticated paged Hosts endpoint. It separates the six-character base name from the module suffix, combines local shortcuts with catalog results, debounces requests and rejects stale replies. The status snapshot includes a catalog content fingerprint, computed from the complete effective host mapping by the status reader rather than the radio event loop. The three controls share the same implementation and selection only changes the field. `diagnostics.js` consumes existing snapshots in the browser; it stores at most 60 samples in memory, and exports only explicit numeric and enumerated fields. Neither module sends new radio probes or changes session timing.

## Version 0.8.6 language and platform boundaries

`ui_preferences.LanguagePreference` is owned by the managed controller and uses atomic JSON writes in authenticated HTTP workers. The preference is independent of station and voice settings, with migration from a valid legacy `web.json`. The public login HTML contains only an allowlisted two-value language flag. `radio_transport.RadioTransport` defines validation, ownership, competing-service checks, connect/close, readiness and device listing. The default `runner.DesktopRadioTransport` uses the prior desktop socket and lock APIs; injected implementations need not expose a file descriptor. `managed_app.application(..., radio_transport=...)` passes the adapter to the same worker. This is the Android preparation seam, not an Android implementation. See [Android roadmap](android.en.md).

## v0.8.7 live stream and Android Preview

`RefSession` owns bounded header metadata and accepted/sent frame counts; stream termination clears it. `WebControl.publish` copies the current snapshot independently of SQLite. `AndroidRadioTransport` uses an opaque native bridge without Java imports; Kotlin owns RFCOMM blocking reads, a bounded queue, a 500 ms write deadline and close. `android_preview.run` runs the shared managed application on the foreground Activity's worker. See [Android](android.en.md).

## v0.8.8

Android GatewayService (connectedDevice, explicit start, START_NOT_STICKY) owns the Python management application and partial wake lock. MainActivity owns the WebView and binding only. DashboardSession issues fresh single-use tickets and invalidates before shutdown. DashboardFiles uses an exact-loopback-origin WebMessagePort and system document picker for allowlisted exports, outside the radio worker. The shared UI reserves a persistent task summary and stable live fields with separate detail views.
