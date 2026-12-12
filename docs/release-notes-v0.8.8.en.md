[简体中文](release-notes-v0.8.8.md) | **English**

# D75Gateway v0.8.8

## Stable layout

Reserve a single task summary row and show task details in an independent scrollable overlay. Keep live station and error/status slots stable through RX/TX/idle, long messages and task completion. Full details remain available; retain bilingual, density and responsive layout options.

## Android Beta

Add a connectedDevice foreground service, notification Open/Stop actions, partial wake lock, independent Activity lifecycle and fresh single-use dashboard tickets. The design targets locked-screen and app switching operation, subject to OS/OEM limits and physical verification. Introduce system document picker JSON import and config/favorites/Hosts/history/diagnostics export (4 MiB per export). Application ID, shared protocols, voice timing and explicit TX authorization remain unchanged.

Include both v0.8.7 Android SDK CI and resource permission hotfixes. Retain existing workflow/artifact names. The APK has not been compiled locally. See [Android Beta](android.en.md).

## Upgrade and validation

Back up runtime data and stop the service. Apply the patch based on v0.8.7 with both hotfixes, or use full source; a separate patch covers clean v0.8.7. Run `python -m tests.run_offline`, `python scripts/check_docs.py`, and optionally `python -m tests.browser_v088 --browser /path/to/chromium`. The maintainer reports the previous release passed testing; this release needs new Windows/Android builds and device regression. Callsign lookup, country/region, persistent quality history, stable signing and network handover validation are deferred. Push the exact `v0.8.8` tag and review CI, asset rights and Draft Release. See [testing](testing.en.md).
