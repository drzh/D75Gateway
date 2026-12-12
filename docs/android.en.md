[简体中文](android.md) | **English**

# Android Beta and roadmap

v0.8.8 retains Android 10+ (API 29), ARM64, Kotlin/Chaquopy, Python 3.13, and application ID `org.d75gateway.preview`. The maintainer reports all v0.8.7 tests passed with both Android hotfixes. This release adds native service and document picker source; no local Android SDK is available, so the v0.8.8 APK, locked-screen operation and native file handling are not yet validated.

## Build and install

1. Push the source and open [GitHub Actions](https://github.com/drzh/D75Gateway/actions). Run **Android Preview APK → Run workflow → main**, or push `v0.8.8`. Download `D75Gateway-Android-arm64-preview` after success (workflow and artifact names retained). APKs are not automatically attached to public Releases.
2. Alternatively install JDK 17, Gradle 8.10.2, Android SDK platform 35/build-tools 35.0.0 and Python 3.13 on Linux; run `bash scripts/build_android.sh`. AGP 8.8.2, Kotlin 2.0.21 and Chaquopy 17.2.0 remain unchanged. Output: `dist/D75Gateway-Android-arm64-preview.apk`.
3. Debug signing is for testing only. Different keys can prevent in-place upgrades. Export important data before uninstalling; uninstall deletes app-private data. Stable signing remains future work; never commit keys.

## Operation and background service

- Pair the TH-D75 in system settings and select Bluetooth Reflector Terminal Mode / DV Gateway. Disconnect other gateways. Open the dashboard in the app and grant Nearby devices permission. On Android 13+, allow notifications if you want notification Open/Stop actions.
- The visible Activity explicitly starts a connectedDevice foreground service. The service owns one shared management application and loopback listener. Enter an authorized callsign and select the paired device, with TX off initially. Save, then explicitly start the radio worker in the dashboard. There is no automatic radio start after reboot or OS process death.
- Screen locking, switching apps, document pickers and Activity recreation do not request service stop. Reopen from the notification or app. Web Stop stops the radio worker only; native Stop service or notification Stop shuts down management, Bluetooth and the CPU wake lock. A partial wake lock is held while the service is active and can increase battery use. It does not defeat Doze, OEM battery management or network restrictions. OS force-stop may terminate communication.
- Reopening issues a fresh single-use ticket; old tickets cannot be reused. Only the ephemeral `127.0.0.1` origin is permitted, with no remote listener. Private `files/gateway/` retains existing data formats.

## File operations

JSON import on Settings, Favorites and Hosts uses the system document picker; existing size and schema validation remain, and imported station settings disable TX. Export config, favorites, Hosts, diagnostics or CSV/JSON/ADIF history through the system save dialog. No automatic upload. Allowlisted filenames and a 4 MiB per-export limit; narrow history filters for larger data. Cancellation does not write data; errors are reported. No broad storage permission or arbitrary path interface. Native file picker behavior needs device acceptance.

## Implementation and limits

Keep AndroidRadioTransport, public BluetoothSocket SPP UUID `00001101-0000-1000-8000-00805F9B34FB`, bounded 32×4096-byte queue, 10-second connection polling, 500 ms write timeout and the shared 20 ms voice pacing. Preserve the v0.8.7 resource hard-link fallback and Android CI SDK discovery hotfix. Broader SPP hardware compatibility remains unverified.

`GatewayService` owns the management lifetime. `MainActivity` binds and polls visible service state without stopping it on Activity exit. `DashboardSession` invalidates its ticket handle before the listener closes. Export uses a WebMessagePort addressed to the exact local origin; no global JavaScript native interface. Android SDK/Gradle compilation, notification permission, Doze, locking and document picker checks require the physical [test plan](testing.en.md).

| Version | Acceptance target |
|---|---|
| v0.8.7 Preview | Maintainer reports tests passed |
| v0.8.8 Beta | Stable layout, connectedDevice service and file operations; new APK and locked-screen acceptance |
| v0.8.9 RC | Network handover, reconnect, battery/long-running stability and stable signing |
| v0.9.0 | Formal Windows/Linux/Android support after hardware acceptance; Linux installer/systemd |

References: [Chaquopy](https://chaquo.com/chaquopy/doc/current/android.html), [Android foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types). Review [licensing notices](../NOTICE.en.md) before distribution.
