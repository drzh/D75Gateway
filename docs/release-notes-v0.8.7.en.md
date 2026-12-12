[简体中文](release-notes-v0.8.7.md) | **English**

# D75Gateway v0.8.7

## Now Talking

Overview shows accepted D-STAR callsign, MY2 suffix, reflector/protocol, destination/routing, start time, duration and voice frames, distinguishing RX/TX/idle/local activity. Current metadata clears after termination, timeout, link loss or stop. Retain recent RX separately; no dependency on SQLite or external callsign lookup. UI polls approximately every two seconds.

## Android Preview

Add Kotlin + Chaquopy 17.2 / Python 3.13 Android 10+ ARM64 source and standalone APK build workflow, sharing the core, public SPP UUID candidate bridge, private data and authenticated loopback WebView. Foreground only, manual start; leaving the app requests stop. APK has not been built locally and the native TH-D75 data channel is unverified. Download the debug APK from Actions after a successful build. See [Android](android.en.md). Background service, file operations, stable signing and network handover validation remain future work.

## Upgrade and validation

Stop the gateway, back up runtime data, apply the v0.8.6-to-v0.8.7 patch and retain the original data. Run `python -m tests.run_offline`, `python scripts/check_docs.py` and reload the dashboard. Push the exact `v0.8.7` tag after CI. Windows build and physical radio regression remain necessary. Default assets, protocol and desktop timing are unchanged; simulated transport and browser tests do not establish physical Android support. External callsign lookup, country/region, QRZ shortcut and persistent quality history are deferred. Review asset and dependency redistribution rights before public distribution. See [testing](testing.en.md).
