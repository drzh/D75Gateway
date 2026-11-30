# Changelog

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
