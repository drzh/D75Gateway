[简体中文](release-notes-v0.8.5.md) | **English**

# D75Gateway v0.8.5

## Highlights

- **Editable reflector dropdown:** type a full target, search by a prefix or digits, or select an item from the dropdown. Suggestions update while typing. Choose the module A–Z, use favorite and recent shortcuts, and page through the current Hosts catalog. The same control is used for linking, adding favorites and startup settings.
- **Safe selection:** keyboard, mouse and touch controls fill the field without issuing a Link, Add or Save action. Full targets remain editable even if not in the current catalog. Module choices are not an online availability check.
- **Live catalog:** update candidates when Hosts or overrides change, including changes with the same entry count. Debounced requests ignore stale results. Compact layout and existing manual favorite ordering are preserved.
- **Local diagnostics:** bounded browser-session buffer depth and jitter charts, passive Bluetooth state guidance and an allowlisted JSON diagnostic export. No callsigns, addresses, credentials, logs or QSO records are included; no automatic upload or new service is used.
- **Compatibility:** unchanged D-STAR protocols and validated Windows 20 ms pacing, four default voice banks, default Hosts, native windowed GUI/CLI builds, task feedback, saved configurations and draft release workflow.

## Upgrade

Stop the gateway and apply the v0.8.4-to-v0.8.5 patch, or replace the source directory while preserving the runtime data directory. Existing settings and favorites need no migration. Run `python -m tests.run_offline`, `node tests/reflector_combo_ui.js` and `node tests/diagnostics_ui.js`. Refresh the browser after upgrading. Push the exact tag `v0.8.5` after CI passes to build both Windows EXEs and prepare a draft GitHub Release.

## Validation and limits

Offline protocol tests, Python unit tests, authenticated loopback HTTP tests, JavaScript checks and Chromium DOM tests with synthetic API responses cover the new controls and regressions. Native Windows EXE building, Bluetooth hardware and public reflector operation still need separate verification. Quality charts are browser-session samples only, not persistent history. External callsign lookup, DXCC/country inference and additional UI languages are deferred. Third-party resource redistribution rights have not been independently verified; review draft assets before publishing.
