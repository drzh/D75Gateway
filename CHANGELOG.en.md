[简体中文](CHANGELOG.md) | **English**

# Changelog

## 0.9.1

- Local decoder setup, persisted selection, explicit private Android APK, and loader diagnostics.
- Demo reopen, localized Windows launcher/tray, Linux build dependency preflight and CSP regression.

## 0.9.0

- Add per-user Linux installer and systemd service, independent Windows Demo launch and binary HTTP check.
- Coordinate cross-platform draft releases with APK version/signature checks.
- Correct optional mbelib-neo 2.2 adapter and add local build/check tools. Native hardware validation pending.

## 0.8.9 — Offline demo and optional RX monitoring

- Run `python -m d75gateway --demo` or `D75Gateway.exe --demo`. In-memory radio and reflector transports reuse session logic, tasks and the Dashboard. The demo uses loopback only and never opens Bluetooth or a live reflector.
- Eleven scenarios, a stepped clock, authenticated v1 API, stable selectors and Playwright regression with optional silent WebM capture. See the [demo and monitoring guide](docs/demo.en.md).
- Bilingual RX monitor with independent volume, off by default. Browsers use Web Audio and Android uses service-owned AudioTrack. Real speech requires a separately installed compatible decoder. The demo uses a test tone.
- Android version code 809 retains the foreground service and adds route recovery, battery settings and optional stable signing. The maintainer verified Home-screen Bluetooth continuity on v0.8.8. See [Android](docs/android.en.md).

## 0.8.8 — Stable layout and Android Beta

- Persistent task summary and independently scrollable overlay; reserve stable geometry for notices and live station fields across RX/TX/idle/disconnect, task completion and long errors. Full details remain accessible. Preserve responsive layout, language and density settings.
- Android connectedDevice foreground service owns the gateway independently of the Activity/WebView. Background/locked-screen operation is the design target; notification opens the dashboard or stops the service. Release Bluetooth and the partial wake lock on shutdown; no automatic radio restart or TX authorization.
- Use the Android system document picker for JSON imports and configuration, favorites, Hosts, history and diagnostics exports. Exact loopback message channel, allowlisted filenames and 4 MiB export limit.
- Include both v0.8.7 Android hotfixes (SDK CI and denied hard links). Add service reattachment/one-use tickets and 16 Chromium layout combinations. Native Beta build, device background operation and file handling still require physical validation.

## 0.8.7 — Now Talking and Android Preview

- Android resource bootstrap: fall back to exclusive file creation and copying when hard links are denied; preserve existing voice and Hosts files. Verify with simulated SELinux denial and managed startup/Echo regression.
- Live accepted RX/TX callsign, MY2, destination/routing, reflector, time and frame count on Overview, independent of history; clear on end, timeout or disconnect.
- Add Kotlin/Chaquopy foreground-only Android Preview source, public SPP candidate Bluetooth bridge, local WebView, private storage and ARM64 APK build CI. APK build and physical validation pending; background operation, stable signing and external lookup deferred.
- Add live state, simulated native bridge, shared Echo and browser regression.

## 0.8.6 — Bilingual documentation and mobile transport preparation

- Default Chinese documentation and matching English pages with reciprocal links; bilingual Windows guides and release notes.
- Always-visible Chinese and English buttons, immediate localization, managed language preference saved before station setup and restored across restart; migrate valid legacy choices. Direct CLI Web settings default to the private data directory.
- Introduce an injectable radio transport contract. Desktop channel 2, provider-specific readiness, locks, 50/20 ms pacing and protocol handlers are preserved. No Android APK yet.
- Add authenticated language, migration, failure, opaque-stream and browser regression tests. See Android roadmap for phased support. External lookup, extra languages and persistent quality history are deferred.

## 0.8.5 — Editable reflector selection and local diagnostics

- Replace the native datalist with a shared editable, searchable reflector picker for Link, Favorites and startup configuration. Case-insensitive prefix/substring filtering, exact module selection, favorite and recent shortcuts, paged current Hosts, mouse/keyboard/touch selection and manual entry are supported. Selection does not issue a radio command.
- Refresh open pickers after catalog changes including same-size overrides; ignore stale search replies. Retain compact layout, manual favorite order and existing authentication.
- Add browser-local bounded buffer/jitter samples, passive Bluetooth troubleshooting guidance and a diagnostic JSON export that excludes private free-form fields. No additional network services, probes or runtime dependencies.
- Add HTTP, JavaScript and rendered Chromium regression coverage. Preserve Windows GUI/CLI packaging, bundled assets, voice timing, protocol handling and draft release automation. External callsign lookup, country inference, additional languages and persistent quality history remain deferred.

## 0.8.4 — Compact dashboard and ordered favorites

- Compact default dashboard with wider desktop layout, responsive grids, reduced spacing, sticky table headers and an optional Comfortable density. Browser-local display preferences persist without changing station settings.
- Manual favorite order is stored using the existing ordered JSON array. Drag and drop, keyboard-accessible move buttons, group-scoped reorder, ordered imports, and in-place edits are supported. Compare-and-swap protects concurrent favorite mutations from stale browser snapshots.
- Optional display sorting by name, protocol, recent links, and retained successful link count. No automatic sort modifies the stored manual order.
- Added authenticated ADIF export of RX observations (UTC, DIGITALVOICE/DSTAR, SWL). TX-only exports are rejected because the counterpart is unknown. Existing CSV and JSON remain available.
- Centralized the existing English and Simplified Chinese dictionaries. Added offline Python/Node regression coverage and release workflow checks. Kept default resources, task feedback, native Windows GUI/CLI separation and validated voice timing unchanged.
- External callsign services, DXCC/country inference and additional translations are deferred. Browser interaction was checked with synthetic API responses; native Windows builds and hardware testing remain release validation tasks.

## 0.8.3 — Desktop lifecycle, task feedback and reflector management

- Build separate windowed and console Windows executables. The graphical launcher no longer depends on an attached terminal. Provide safe standard streams, startup diagnostics, an original radio icon and file version information; retain the tray and explicit Exit behavior.
- Add per-ID queued/running/completed/failed/cancelled/timeout task feedback. Link tasks wait for matching protocol acknowledgement, previews for local frame delivery, Hosts tasks for catalog application, and lifecycle tasks for the actual worker transition. Explicit unlink confirms local unlink, not a remote ACK. Preserve command queue bounds and radio-thread ownership.
- Add searchable, paged reflector discovery with protocol and module selection, grouped/named favorites and JSON import/export, recent confirmed links, and explicit host overrides including XLX transport selection. Separate overrides from downloaded tables and serialize edits with refreshes. Preserve standard protocol ports and active sessions.
- Add opt-in Windows login startup, minimized launch, per-user data folder access, and manual stable-version lookup. No automatic download or installation.
- Merge the CI runner and Python 3.9 HTTPError cleanup fixes and Node.js 24 actions. Add automated tag builds, checksums, wheel/source archives and draft GitHub Releases. Do not overwrite a published release.
- Retain default assets, private data, all four voices, the validated Windows timing hotfix and existing gateway protocols. See the release notes for offline verification and remaining physical Windows and browser testing.

## 0.8.2 — Managed desktop launcher and monitoring

- Add a Tk Windows launcher with Start/Stop, browser setup, status, live logs and optional system tray. The shared loopback management listener remains available while the radio is stopped or unavailable. Keep the console and direct CLI entry points.
- Add validated station configuration, legacy configuration migration, local one-use browser login tickets, paired device enumeration on Windows, and configuration import/export with TX disabled on import/export. Preserve private runtime resources and history.
- Reorganize the bilingual dashboard into Overview, Last Heard, History, Hosts, System and Settings. Add background CPU/memory/uptime/disk monitoring and observed frame, buffer and scheduling diagnostics. Unsupported metrics are unavailable, not guessed.
- Merge the maintainer-validated Windows high-resolution timing fix. Retain nominal 20 ms voice frames and no catch-up bursts. Remove the generic Mandarin selection and migrate it to an explicit installed voice; retain both Mandarin banks and English banks.
- Extend Windows build and CI recipes to include Tk/tray resources and smoke checks. Add management regression tests. Windows frozen execution, actual GUI/tray interaction and hardware regression require validation. OS-login startup and automatic software update checking are deferred.

## 0.8.1 — Bundled defaults and persistent QSO history

- Bundle four maintainer-supplied voice pairs and three initial host tables with upstream baselines. Seed only missing assets into writable runtime directories; never replace existing local overrides or voice pairs. Exclude runtime locks, refresh status and backups. Include the defaults in wheels and the Windows one-file build.
- Record completed accepted network RX/TX streams and reflector link events in a local SQLite database with a bounded background writer, rolling retention, failure isolation and an explicit privacy opt-out. No speech or slow-data payloads are stored.
- Add authenticated read-only history, persistent Last Heard, filtered search, rolling statistics, bounded CSV/JSON exports and bilingual dashboard controls. Distinguish normal endings, timeouts, interrupted streams and link loss.
- Preserve existing D-STAR pacing, local-only Echo/announcements, TX opt-in, host refresh and Windows preview. No extra runtime dependencies; the online callsign directory lookup is deferred.
- The supplied defaults are included at the maintainer's request; confirm third-party redistribution rights before public distribution. Windows frozen build and physical radio tests remain pending.

## 0.8.0rc3 — Native Windows preview

- Use native CPython Winsock RFCOMM on Windows, a named radio mutex, cross-platform host refresh locks, separate-provider readiness and platform-specific file persistence. Preserve Linux behavior and all network protocol implementations.
- Add a first-run Windows console launcher with persistent per-user settings, explicit TX opt-in, local dashboard token, Bluetooth diagnostics and maintenance subcommands.
- Allow explicitly requested speech-free startup if the default AMBE bank is missing. Never send synthetic speech or disable Echo; report actual voice availability in the dashboard.
- Add a Windows x64 PyInstaller build recipe and manually triggered GitHub Actions workflow with native offline regression and frozen executable smoke tests. The executable is not included in this source archive.
- Keep mutable data under LOCALAPPDATA on Windows, limit Windows HTTP binding to loopback, and keep private/third-party voice data out of the public build.
- Native Windows CI, executable and hardware testing remain pending; this is not a stable Windows release.

## 0.8.0rc2 — Resilient host updates and English documentation

- Use ordered, configurable HTTPS host-list sources, a D75Gateway user agent, validation and bounded retry scheduling. Report source URLs and HTTP errors rather than hiding failed downloads.
- Import missing local tables where available and start with a usable partial local catalog; move its refresh into the background. A fresh install without a usable catalog still requires a successful download or local import.
- Apply explicit local host overrides immediately on load, retain existing records when refresh fails, and persist last successful refresh metadata.
- Display per-prefix reflector counts, actual source and refresh status; allow runtime interval changes in the authenticated dashboard. Interval changes are process-local, not persisted. Distinguish manual-only updates from fully offline mode.
- Add `resource_setup --init-dirs` and automatic creation of default resource directories.
- Translate all current repository documentation to English and add WSL setup guidance. Preserve bilingual UI and existing voice banks.
- Add offline regression tests for HTTP failures, failover, local bootstrap, overrides, scheduling and status. Actual public source availability and hardware behavior still require validation.

## 0.8.0rc1 — Compact Mandarin and managed Hosts

- Trim outer PCM silence before AMBE encoding; retain 30 ms token guards and 120 ms phrase tail by default. Default TTS rate +5%; optional whole-identifier clips and assembled sample. Existing banks remain readable. Regenerate Chinese banks to hear the change.
- Fetch missing host tables at network startup (private default directory); periodic HTTPS refresh every 24 hours, manual CLI/Web refresh, validated merge and local overrides, upstream snapshots and previous-file backups. Existing active network stream is not interrupted.
- Add authenticated dashboard preview of selected voice and real link status without saving settings; add Hosts update status and HEAD support.
- Preserve existing protocols, 20 ms voice pacing, state schema and all 56 gateway self-tests. New synthetic tests cover host update, PCM and web operations. Optimized real speech and actual WSL/Pi-Star integration require radio testing.
- No additional runtime Python dependencies; no system install, firewall or persistent OS configuration changes.

## 0.7.2rc1 — Portable private resources

- Add local resource importer and validation for three host tables, two English AMBE banks and optional Mandarin banks. Existing files are not overwritten.
- Default to package-local `resources/hosts` and `resources/audio`; support `--data-dir` and original explicit directory overrides.
- Allow an explicitly absent D75Link systemd unit while retaining the safety check against active or unknown states.
- Keep private data out of Git; no protocol changes, OS changes or new Python dependencies. Hardware test pending.

## 0.7.1rc1 — Mandarin voice preflight

- Add single-sentence `--sample` generation and basic encoder duration validation.
- Add dry-run-first `voice_preview` for raw D-STAR frames, using the existing gateway lock, local-only Bluetooth and 50/20 ms pacing.
- Add synthetic generator and socket-pair preview tests; preserve all 56 gateway regression tests.
- No new runtime dependencies or network protocol changes. Actual TTS, xombe encoding and radio sound remain unverified.

## 0.7.0 — modular baseline

- Split the v0.7 monolithic gateway into explicit protocol, session, persistence, audio, resolver, runner, CLI and Web modules.
- Separate dashboard HTML, CSS and JavaScript; render the same inline HTTP response as v0.7.
- Retain all five regression suites and old command-line wrapper entry points.
- Add offline synthetic fixtures, GitHub Actions workflow, package metadata and maintenance documentation.
- Keep network defaults, CLI options, JSON schema, token auth and protocol/audio behavior unchanged.
- No new network or hardware functionality. Actual Pi-Star/TH-D75 regression and real Chinese TTS/AMBE audio validation remain pending.
