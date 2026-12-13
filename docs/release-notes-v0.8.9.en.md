[简体中文](release-notes-v0.8.9.md) | **English**

# D75Gateway v0.8.9

Development build based on the maintainer-tested v0.8.8. Device acceptance is pending.

## Changes

- Run `python -m d75gateway --demo` or `D75Gateway.exe --demo`. In-memory radio and reflector transports reuse session logic, tasks and the Dashboard. The demo uses loopback only and never opens Bluetooth or a live reflector.
- Eleven scenarios, a stepped clock, authenticated v1 API, stable selectors and Playwright regression with optional silent WebM capture. See the [demo and monitoring guide](demo.en.md).
- Bilingual RX monitor with independent volume, off by default. Browsers use Web Audio and Android uses service-owned AudioTrack. Real speech requires a separately installed compatible decoder. The demo uses a test tone.
- Android version code 809 retains the foreground service and adds route recovery, battery settings and optional stable signing. The maintainer verified Home-screen Bluetooth continuity on v0.8.8. See [Android](android.en.md).

## Acceptance

Before release, verify both Windows executables, Android package upgrades and signatures, network handover, screen lock, real decoding and sustained RX, explicit unlink and read-only behavior. Export settings and favorites before upgrading. Verify the installed version and certificate. Radio reception still works without a decoder.
