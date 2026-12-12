[简体中文](AGENTS.md) | **English**

# Repository instructions for coding assistants

- Read `docs/architecture.md` and `docs/testing.md` before changes.
- Runtime targets: Linux/Pi-Star Bullseye ARM32, Python 3.7+, and experimental Windows x64 with CPython 3.12; standard library only for the gateway core. Optional Windows tray dependencies are bundled into the executable; PyInstaller is a build-time tool.
- Preserve RFCOMM channel 2, 50 ms header gap and 20 ms voice scheduling; do not introduce catch-up bursts.
- Keep Bluetooth/UDP ownership in the runner thread. Web operations go through bounded command queue; do not block radio event loop with DNS or fsync during streams.
- Never report success before valid server acknowledgement; preserve desired vs confirmed state, explicit unlink, refused-state handling, and listen-only/OKRO gates.
- Local announcements/Echo must never be forwarded to public reflectors. No web PTT.
- Preserve CLI options and persisted JSON schema unless explicitly requested; do not modify the Pi-Star filesystem or systemd configuration in runtime code.
- Update one focused module and its tests. Run `python3 -m tests.run_offline`; additionally test both real English banks where available, and hardware where applicable. Do not claim synthetic fixtures validate speech quality or public network access.
- Keep HTML/CSS/JS edits in `d75gateway/web/assets/`. Maintain CSP, authenticated API, and text-only rendering of untrusted fields.
- Do not store user radio captures, callsigns/MAC addresses, tokens, local history or unapproved speech assets in Git. No network or real hardware required in CI.

- Keep the maintainer-supplied default resources in `d75gateway/resources/defaults/` and include them in package and executable builds; preserve the originals. Keep mutable imported Hosts, AMBE banks and history ignored or under an explicit data directory. Validate imports and preserve existing custom host entries. Verify redistribution rights before public release.

- Host refresh must validate all selected downloads before writing, preserve custom entries and leave current runtime catalog on failure. Keep HTTP/HTTPS/fsync off the radio loop. No live public downloads in CI.
- Shorten Mandarin token boundaries in offline PCM preparation, not by changing 20 ms pacing or blindly dropping encoded AMBE frames. Keep old banks and normal status semantics compatible.

- Maintain paired Simplified Chinese (default) and English documentation, release notes and contribution instructions. Keep reciprocal language links and update both versions together. Preserve localized interface and voice strings.
- Use only documented, authorized HTTPS host-list sources and identify requests as D75Gateway. Do not impersonate another client or bypass access restrictions. Retain usable local catalogs on download failure.

- Keep the Windows transport layer separate from protocol/session logic. Never mix Windows Winsock service providers in a single select call. Keep the Windows dashboard loopback-only during this preview. Test the actual Windows binary and physical radio before claiming native Windows support is stable.

- QSO history is local metadata only; no AMBE or slow-data bytes, no external callsign lookup by default. Keep database I/O, pruning, searches and exports off the radio thread; bound queues and exports, handle errors without stopping the gateway, and preserve authentication.

- Keep the managed Web listener independent of the radio worker. Validate configuration, require explicit TX opt-in, serialize Start/Stop and release ownership before reporting stopped. Keep metrics sampling and file logging off the radio loop. Never substitute an estimated sequence gap for measured end-to-end packet loss. Preserve the validated high-resolution Windows timing fix.

- Track accepted asynchronous commands by task ID. Only report link completion on matching protocol acknowledgement, preview completion after local frame delivery, host completion after catalog application, and lifecycle completion at the actual worker transition. Retain terminal outcomes and distinguish timeout from eventual automatic recovery. Never make the GUI depend on a console or modify the timing hotfix.
- Preserve the distinct GUI/CLI Windows PE subsystems and startup log fallback; auto-start must remain opt-in and update checking manual. Draft releases require asset-rights review before publication; do not overwrite published release assets.

- Preserve the existing ordered favorites array; automatic display sorts and group filters must never overwrite manual order. Keep stale-client compare-and-swap checks. Density and sort preferences are browser-local. Do not infer QSO completion or missing TX correspondents when exporting history; ADIF RX reports are observations only.

- Keep the editable reflector picker shared across the three fields. Selecting a candidate only populates the field; preserve explicit Link/Add/Save and the existing resolver. Filter against current effective Hosts, cap results, reject stale asynchronous replies, and never imply that module choices are live. Browser quality samples are bounded and ephemeral. Diagnostic exports must use an explicit allowlist of numeric/status fields; exclude all private free-form content and never upload automatically.

- Keep the managed UI preference independent of station and voice settings. Preserve valid legacy choices, authenticate mutations, and report unsuccessful writes. Do not let stale browser polls undo a language selection.
- Keep Android-specific dependencies outside the shared core. The injected RadioTransport must own connection cleanup, bounded I/O and readiness; never assume a native stream is selectable. Retain the desktop channel 2, existing locks and timing. Android Beta uses a started foreground service independent of the Activity, explicit Stop, no automatic radio restart, and release of Bluetooth and wake lock. The new native build and public SPP bridge require real build and hardware validation; do not claim device compatibility or background operation from simulations.
