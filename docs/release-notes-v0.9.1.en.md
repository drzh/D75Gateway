[Chinese](release-notes-v0.9.1.md) | **English**

# D75Gateway v0.9.1

## Changes

- Optional local mbelib-neo 2.2.0 setup helper for Windows x64, Linux/WSL and Android ARM64. Reuse a reviewed installed package or local source tree; no automatic download of the vocoder. Versioned desktop installation and PCM smoke check before saving the selection. Existing v0.9.0 decoder binaries remain ABI-compatible.
- Desktop RX decoder selection is persistent, with explicit environment override precedence, CLI status/set/clear/check and Windows launcher selection. Loader errors are exposed in status/tooltips and logs without blocking the radio.
- Local Android decoder packaging is explicitly opt-in; the default public APK excludes staged decoder libraries and release verification rejects them. Keep signing identities stable. Secure RFCOMM remains unchanged.
- Reopen the existing independent Demo dashboard with a new short-lived one-use ticket, rather than reporting that it is already open. Launcher/tray labels follow the saved UI language. Demo API v1 is unchanged.
- Linux installer preflights build dependencies, accepts an existing build virtualenv, or explicitly creates an isolated build environment. Wheel installation stays offline by default. Browser regression uses a CSP-compatible function expression.

## Verification and release gates

The maintainer confirmed real received voice monitoring on Windows x64, Linux/WSL x64 and Android ARM64 (Galaxy Tab S9 FE) with v0.9.0. The earlier Android Bluetooth connection problem was resolved by reinstall; its cause is not established. No insecure Bluetooth fallback or protocol changes are introduced. v0.9.1 still requires native Windows EXE and Android APK builds, physical device acceptance, long-duration and lock-screen checks, Raspberry Pi boot/decoder checks, and review of bundled resource/dependency redistribution rights. Offline fixture tests are not a real vocoder or hardware test. No automatic public release or codec distribution. Video generator integration and Pi-Star deployment are out of scope; existing offline Demo and browser regression remain supported.

See [decoder setup](decoder.en.md), [deployment](deployment.en.md), [Android](android.en.md), [Windows launcher](windows-launcher.en.md) and [release workflow](release.en.md).
