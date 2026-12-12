[简体中文](android.md) | **English**

# Android Preview and roadmap

v0.8.7 includes Android Preview **source and a build workflow**. The development environment has not built or installed the APK and has not validated physical Android / TH-D75 communication. The target is Android 10+ (API 29), ARM64, without root, Termux, BlueDV or external Python. Application ID: `org.d75gateway.preview`.

## Build and install

1. After pushing the source, open [GitHub Actions](https://github.com/drzh/D75Gateway/actions), select **Android Preview APK → Run workflow**; the `v0.8.7` tag also triggers the build. On success download and unpack the `D75Gateway-Android-arm64-preview` artifact. Experimental APKs are not automatically uploaded to Release.
2. Alternatively install JDK 17, Gradle 8.10.2, Android SDK platform 35 / build-tools 35.0.0 and Python 3.13 on Linux, then run `bash scripts/build_android.sh`. The project uses AGP 8.8.2, Kotlin 2.0.21 and Chaquopy 17.2.0 (embedded Python 3.13). Output: `dist/D75Gateway-Android-arm64-preview.apk`.
3. Debug signing is for testing only. Install only from a trusted build. Debug keys may differ between CI runners and prevent in-place upgrades; uninstalling deletes app-private data. Stable release signing remains future work. Never commit keys.

## First physical checks

- Pair TH-D75 in Android Bluetooth settings and select Bluetooth Reflector Terminal Mode / DV Gateway on the radio. Disconnect other gateways from the radio.
- Open Preview, press Open dashboard and grant Nearby devices permission if prompted. Keep the app visible: locking the screen, leaving the app or switching to another app requests stop. Reopening requires manual startup. This version does not have a Foreground Service or guaranteed background operation.
- In the Web setup enter an authorized callsign and select the paired radio or enter its MAC. Leave startup reflector empty and TX disabled. Save and explicitly Start. Check Bluetooth status, then test local Echo from the radio, then receive via REF/XRF/DCS/XLX. Enable network TX only when authorized. Test two-way audio, disconnects, reconnection, exit and 20 ms pacing.
- Public SPP UUID `00001101-0000-1000-8000-00805F9B34FB` is a **candidate** data service, not verified to map to TH-D75 RFCOMM channel 2. If it fails, report the app log and radio settings. No hidden fixed-channel fallback. Bluetooth connection alone does not establish the gateway protocol works.

## Implementation and limits

`AndroidRadioTransport` reuses the shared runner and protocol implementations. Kotlin `RadioBridge` uses public BluetoothSocket. Python polls connection for at most ten seconds; native reads run in a worker, with a bounded 32×4096-byte queue which disconnects on overflow, bounded 500 ms writes and cancellable close. Python polls the opaque stream and separately checks UDP readiness. Real timing, throughput and battery consumption remain unmeasured. Synthetic native-interface regression exercises partial reads, cancellation, EOF, write errors, shared Echo, start/stop and loopback authentication; this is not physical Bluetooth validation.

The foreground WebView is restricted to its ephemeral `127.0.0.1` HTTP origin, authenticated using a one-use ticket and bearer token. No JS native interface or remote listener. Data in app-private `files/gateway/` uses the existing language, favorites, Hosts and history formats. TX is opt-in; no phone microphone or additional AMBE codec. WebView file upload/download, complete Android lifecycle, network transitions and battery behavior remain unvalidated. Keep the screen on for initial testing.

| Version | Acceptance target |
|---|---|
| v0.8.6 | Transport seam, bilingual documentation and persistent language |
| v0.8.7 Preview | Source, standalone APK build and real Bluetooth/Echo/reflector validation |
| v0.8.8 Beta | Full WebView/config/file operations, connectedDevice foreground service, locked-screen tests |
| v0.8.9 RC | Network handover, reconnect, battery/stability and stable signing |
| v0.9.0 | Formal Windows/Linux/Android support after hardware acceptance; Linux installer/systemd |

References: [Chaquopy Gradle documentation](https://chaquo.com/chaquopy/doc/current/android.html), [BluetoothSocket](https://developer.android.com/reference/android/bluetooth/BluetoothSocket), [foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types). Review [licensing notices](../NOTICE.en.md) before distribution.
