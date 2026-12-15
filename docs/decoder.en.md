[Chinese](decoder.md) | **English**

# Optional local D-STAR RX decoder

The v0.9.0 maintainer verified real D-STAR monitoring on Windows x64, WSL Linux x64 and Android ARM64 with mbelib-neo 2.2.0. v0.9.1 keeps the same adapter ABI, receive-only behavior, 20 ms radio timing and opt-in monitor; it makes setup repeatable. Real v0.9.1 hardware acceptance is still required. The adapter is not a vocoder and the public EXE, wheel, source and APK do not bundle one. Review the [upstream project](https://github.com/arancormonk/mbelib-neo/tree/v2.2.0), licenses, patents and distribution terms before using any local library. Only select native code you trust and are authorized to use.

## Reuse the decoder you already built

No recompilation is needed if the v0.9.0 decoder still loads and passes the check. Stop the gateway worker first. In the Windows launcher choose **Configure RX decoder** and select the trusted `d75rx.dll` (with its dependencies available), then restart the worker. The launcher stores the selection in the private runtime data directory. The console CLI or Python installation also supports:

```powershell
python -m d75gateway --decoder check "$env:LOCALAPPDATA\D75Gateway\decoder\d75rx.dll"
python -m d75gateway --decoder set "$env:LOCALAPPDATA\D75Gateway\decoder\d75rx.dll"
```

For Linux/WSL, use the actual absolute path (the examples assume the installed user's default data directory):

```bash
python3 -m d75gateway --decoder check /absolute/path/to/libd75rx.so
python3 -m d75gateway --decoder set /absolute/path/to/libd75rx.so
python3 -m d75gateway --decoder status
```

`--data-dir` after the decoder action selects a different private directory. `--decoder clear` removes only the saved preference, not the library. `D75_RX_DECODER` continues to override the preference, including a missing or invalid path; remove it from the environment and, if configured, the systemd `decoder.env` file to use the saved preference. Restart the relevant process/worker. No automatic discovery or download of unapproved libraries. Selection does not automatically enable audio, and a successful load is not proof of speech quality. On load failure, monitor status includes an error tooltip, also written to the gateway logs. The gateway continues running without local monitoring.

## Build and install from approved local dependency

Run the following from the source root using a Python interpreter. The helper requires CMake and a target compiler; it never installs system packages or fetches mbelib-neo. Supply either `--mbelib-prefix` (reuse an already installed 2.2.0 CMake package) or `--mbelib-source` (a reviewed local source tree of exactly v2.2.0). The helper builds the adapter, installs the dependency beside it in a new versioned directory, runs the PCM ABI smoke check on desktop, and saves the selection only after that check passes. Previous files are retained. No service starts automatically.

Windows, using the VS 2022 C++ workload, x64 SDK and an installed library:

```powershell
python -m scripts.setup_rx_decoder --approve-local --target windows --mbelib-prefix "$env:LOCALAPPDATA\D75Gateway\mbelib-neo"
```

Linux/WSL with C/C++, CMake and the previously installed local dependency:

```bash
python3 -m scripts.setup_rx_decoder --approve-local --target linux --mbelib-prefix "$HOME/.local/opt/mbelib-neo"
```

Use `--mbelib-source /path/to/mbelib-neo` instead of `--mbelib-prefix` to build a reviewed local tree first. Desktop builds enable upstream tests; the Windows upstream constant-condition C4127 warning is not treated as an error by the helper. Android cross-builds do not attempt host execution of target tests. Use `--cmake`, `--generator`, `--data-dir` or `--output-dir` to override local paths. The default native Linux RPATH is `$ORIGIN`, so the new adapter can find its adjacent dependency without global `LD_LIBRARY_PATH` changes (existing manually built adapters may still need that variable). If a source build fails, preserve the old installed selection and inspect the printed build error. A failing upstream test is not silently ignored.

## Android: explicit local-only packaging

The public Gradle build ignores `android/app/src/main/jniLibs/` in v0.9.1. Existing staged v0.9.0 binaries are not deleted. To build a private APK, explicitly pass a directory containing `arm64-v8a/libd75rx.so` and `arm64-v8a/libmbe-neo.so`. Both must be Android ARM64 native libraries. For example, from `android/`:

```powershell
gradle "-Pd75LocalDecoderDir=C:\path\to\jniLibs" :app:assembleDebug
```

Or, from the source root, use the setup helper to build the adapter against your existing Android mbelib-neo installation and stage both libraries outside the project:

```powershell
python -m scripts.setup_rx_decoder --approve-local --target android --mbelib-prefix "$env:LOCALAPPDATA\D75Gateway\mbelib-neo-android-arm64"
```

Add `--build-apk --gradle C:\path\to\gradle.bat` to also build and verify a private debug APK. Optionally pass `--sdk`, `--ndk`, `--cmake`, `--java-home`, and `--build-python` (Chaquopy host Python 3.13 executable). Android SDK/NDK, Ninja, CMake, Gradle, JDK and build Python must be installed already. The validated v0.9.0 toolchain used NDK 30.0.16248370, SDK CMake 4.1.2, ARM64, and API 28 for the native library; the app's minSdk remains 29. The helper checks the ARM64 ELF shared-library headers and the two exact APK entries; it does not prove runtime loader compatibility or 16 KB alignment. Use the actual toolchain/AGP compatibility requirements. An APK upgrade requires the same application ID and signing key; do not uninstall just to bypass an update error without backing up private data. Debug APKs are for local testing; public release verification rejects the optional decoder libraries. Never commit these binaries or redistribute without authorization.

## Acceptance

The checker reads up to 250 AMBE frames and validates 160 little-endian 8 kHz PCM samples per frame, reporting peak and average decode time; it does not play, save or transmit voice. The simulated ABI test is not real AMBE decoding. Actual speech, latency, and long-running operation must be checked independently. Monitoring remains off by default and is not part of TX or radio scheduling. Demo playback remains a test tone.
