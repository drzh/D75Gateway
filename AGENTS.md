# Repository instructions for coding assistants

- Read `docs/architecture.md` and `docs/testing.md` before changes.
- Runtime target: Linux/Pi-Star Bullseye ARM32, Python 3.7+, standard library only.
- Preserve RFCOMM channel 2, 50 ms header gap and 20 ms voice scheduling; do not introduce catch-up bursts.
- Keep Bluetooth/UDP ownership in the runner thread. Web operations go through bounded command queue; do not block radio event loop with DNS or fsync during streams.
- Never report success before valid server acknowledgement; preserve desired vs confirmed state, explicit unlink, refused-state handling, and listen-only/OKRO gates.
- Local announcements/Echo must never be forwarded to public reflectors. No web PTT.
- Preserve CLI options and persisted JSON schema unless explicitly requested; do not modify the Pi-Star filesystem or systemd configuration in runtime code.
- Update one focused module and its tests. Run `python3 -m tests.run_offline`; additionally test both real English banks where available, and hardware where applicable. Do not claim synthetic fixtures validate speech quality or public network access.
- Keep HTML/CSS/JS edits in `d75gateway/web/assets/`. Maintain CSP, authenticated API, and text-only rendering of untrusted fields.
- Do not store user radio captures, callsigns/MAC addresses, tokens or third-party speech resources in Git. No network or real hardware required in CI.

- Keep imported Hosts and AMBE banks under ignored `d75gateway/resources/` or an explicitly selected data directory. Never include these private resources in public source releases. Validate imports and preserve existing custom host entries.

- Host refresh must validate all selected downloads before writing, preserve custom entries and leave current runtime catalog on failure. Keep HTTP/HTTPS/fsync off the radio loop. No live public downloads in CI.
- Shorten Mandarin token boundaries in offline PCM preparation, not by changing 20 ms pacing or blindly dropping encoded AMBE frames. Keep old banks and normal status semantics compatible.

- Write all repository documentation, release notes, developer guides and contribution instructions in English. Preserve localized interface and voice strings.
- Use only documented, authorized HTTPS host-list sources and identify requests as D75Gateway. Do not impersonate another client or bypass access restrictions. Retain usable local catalogs on download failure.
