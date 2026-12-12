[简体中文](android.md) | **English**

# Android roadmap

**v0.8.6 is transport preparation only. There is no APK and no claim of Android hardware support.** The goal is one repository with a shared Python D-STAR core and a standalone app requiring no root, Termux, BlueDV or external Python installation.

| Version | Acceptance target |
|---|---|
| v0.8.6 | Bilingual documentation, persistent language, injectable transport and desktop regression |
| v0.8.7 Preview | Minimal Kotlin + Chaquopy APK, tentative Android 10+ ARM64; real TH-D75 Bluetooth, Echo and REF/XRF/DCS/XLX tests |
| v0.8.8 Beta | Embedded loopback WebView, configuration, private storage, favorites/history/voice, connectedDevice foreground service and locked-screen tests |
| v0.8.9 RC | Wi-Fi/cellular handover, reconnection, battery and stability tests, APK build/signing |
| v0.9.0 | Formal Windows/Linux/Android support after hardware acceptance; Linux installer/systemd |

## Implemented transport boundary

`d75gateway/radio_transport.py` defines the contract. `runner.DesktopRadioTransport` keeps native RFCOMM channel 2, separate Windows provider polling, Linux ownership and D75Link checks, 10 s connect and 0.5 s stream timeouts. Inject a platform adapter via `managed_app.application(data, port, radio_transport=adapter)` to reuse the existing runner, protocol, history and Web layers.

- `validate()` checks capability and permissions before startup; `ownership(address)` returns an exclusive context manager with guaranteed cleanup.
- `check_available()` checks competing services before each connection. `connect(address, stopping)` yields a bounded byte stream (`recv(n)`, `sendall(bytes)`), maps errors to OSError, returns empty bytes on EOF, and must cancel blocking operations when possible.
- `readable(stream, udp, timeout)` returns readable objects without consuming data or assuming a native file descriptor; it preserves UDP readiness and bounded deadlines. `devices()` lists paired device name/address dictionaries without active discovery.

The tests use a synthetic stream without `fileno` and a local socketpair to exercise actual shared runner start/stop, EOF/reconnect, enumeration and ownership cleanup without desktop Bluetooth APIs. No Java/Kotlin adapter, Gradle project, Android emulator or physical Android test is delivered here.

## Next-stage design and acceptance

- Use public Android `BluetoothSocket` and SDP UUID discovery. Standard SPP `00001101-0000-1000-8000-00805F9B34FB` is a candidate that must be verified against the TH-D75 gateway data service; avoid hidden fixed-channel APIs and report failures instead of guessing.
- Embed Python via Chaquopy; implement a bounded native byte-stream bridge or private socketpair, with cancellable close. Only the runner sends MMDVM/UDP. Preserve 50/20 ms pacing without bursts; test actual audio, partial reads, EOF, connect timeouts, recovery and shutdown.
- Request Bluetooth/network/notification permissions as appropriate to Android version. Use a user-visible connectedDevice foreground service with Stop. Doze, vendor battery policy and network handover require device testing; continuous background operation is not guaranteed. Use app-private data, loopback token authentication and WebView origin restrictions; RX-only by default, no web PTT. The radio handles AMBE encoding/decoding; no phone microphone or codec is planned.
- Later add Gradle CI, ARM64 packaging and a protected stable signing key for in-place upgrades. Never commit the key. Review Chaquopy, Android dependencies and bundled resource distribution rights before publishing.

References (recheck version-specific requirements at implementation): [BluetoothSocket](https://developer.android.com/reference/android/bluetooth/BluetoothSocket), [foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types), [Chaquopy](https://chaquo.com/chaquopy/).
