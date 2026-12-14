[简体中文](decoder.md) | **English**

# Optional local D-STAR RX decoder

The v0.9.0 adapter targets the mbelib-neo 2.2.0 D-STAR API and corrects the legacy invocation. It is not a vocoder implementation and never downloads or installs one automatically. Review the [upstream project](https://github.com/arancormonk/mbelib-neo/tree/v2.2.0), licenses, patents and redistribution terms first. Only load a trusted and approved local library. Real compilation and speech quality require testing; the fixture ABI test is not a real decode test.

Install an approved mbelib-neo 2.2.x with its CMake package, then from the source root:

```bash
cmake -S scripts/rx_decoder -B build/rx-decoder -DCMAKE_PREFIX_PATH=/path/to/approved/mbelib-install
cmake --build build/rx-decoder --config Release
python -m scripts.check_rx_decoder /absolute/path/to/libd75rx.so
```

On Windows use the actual `d75rx.dll` location and make its dependencies available. Set the environment variable in PowerShell before launching:

```powershell
$env:D75_RX_DECODER = 'C:\path\to\d75rx.dll'
.\D75Gateway.exe
```

On Linux set `export D75_RX_DECODER=/absolute/path/to/libd75rx.so`. For the systemd user service, put `D75_RX_DECODER=/absolute/path/to/libd75rx.so` in `~/.config/d75gateway/decoder.env` and restart. For Android, locally cross-build approved ARM64 NDK libraries and dependencies, stage them in `android/app/src/main/jniLibs/arm64-v8a/` and build the APK. Never commit or distribute unapproved libraries.

The smoke checker reads up to 250 AMBE frames, validates the 160 little-endian 8 kHz PCM samples per frame and reports peak and average decode time. It does not play, save or transmit voice. Verify real received speech quality and latency separately. Missing libraries leave the gateway operational with monitoring unavailable; decoder errors disable local playback. Monitoring remains off by default and independent of TX, Bluetooth and 20 ms scheduling. Demo audio is a test tone rather than decoded AMBE.
