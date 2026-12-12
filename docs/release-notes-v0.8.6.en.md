[简体中文](release-notes-v0.8.6.md) | **English**

# D75Gateway v0.8.6

## Highlights

- Always-visible **简体中文 | English** buttons replace the language menu on login and all dashboard pages, including setup. The active choice is highlighted; controls and status labels change immediately. Original logs and free-form error details remain as emitted.
- Fresh installs default to Chinese and valid legacy preferences migrate. Managed `ui-language.json` persists authenticated choices independently of station, favorites and AMBE voice, through stop/start and application restart. Pre-login choices are staged in the browser; failed writes are reported. Direct CLI Web settings default to `DATA_DIR/web.json`.
- Bilingual Chinese-default documents and Windows distribution guides with reciprocal links. Full prior English documents are preserved; some Chinese historical/developer documents are condensed. Current features are covered in both.
- Injectable `RadioTransport` prepares for Android while retaining native desktop channel 2, locks, readiness, timeouts and existing 20 ms scheduling. Added synthetic non-selectable stream regression. No APK in this version.
- Existing protocols, four default voices, 3,010 catalog entries, ordered favorites, editable reflector pickers, diagnostics, Windows GUI/CLI and draft release behavior are retained.

## Upgrade

Stop the gateway, back up private runtime data, apply the v0.8.5-to-v0.8.6 patch or update source while retaining that data. Run `python -m tests.run_offline`, `python scripts/check_docs.py` and JavaScript checks. Reload the dashboard. Push the exact `v0.8.6` tag after CI passes and review the draft before publishing.

## Validation and limits

The maintainer reported successful v0.8.5 physical testing. Offline, loopback HTTP, synthetic stream and Chromium DOM tests with synthetic API responses do not certify the v0.8.6 frozen Windows build or Android hardware. These require separate device validation. Android Preview is targeted for v0.8.7; external callsign lookup, country inference, persistent quality history, custom speech and additional UI languages remain deferred. Confirm default asset redistribution rights. See [testing](testing.en.md) and [Android roadmap](android.en.md).
