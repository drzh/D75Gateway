[简体中文](demo.md) | **English**

# Demo, automation and local RX monitoring

## Launch

```bash
python -m d75gateway --demo --port 8765 --demo-profile qso
```

Open the printed one-use URL on the same computer within 90 seconds. Press Ctrl+C to exit. Windows GUI users can start `D75Gateway.exe --demo` and close the demo window to exit. Use a separate browser context and demo token. Only 127.0.0.1 is bound. Configuration and events live in memory. No Bluetooth, external DNS, reflector sockets or real Hosts downloads are used. TX is simulated. Live and demo modes require separate launches.

## Automation contract v1

Use `--demo-manual --web-token-file PATH` for automation. Supply 32 to 128 URL-safe characters in a private file (mode 600 on Linux). Send `Authorization: Bearer TOKEN` and JSON objects with `Content-Type: application/json` for POST. All paths below are relative to `/api/demo/v1/`. Live mode returns 404.

| Method | Path | Behavior |
|---|---|---|
| GET | status / scenarios / tasks / events | Snapshot, scenario names, tasks or last 100 events |
| POST | start / reset / stop | Send {} to start fresh, reset or stop simulation while keeping HTTP available |
| POST | scenario | `{"name":"qso"}` resets and plays the scenario |
| POST | advance | `{"ms":9000}` in 20 ms increments up to 60000 ms |
| POST | event | `{"event":"rx_start","callsign":"N0CALL","reflector":"XLX002A","protocol":"DCS","duration_seconds":15}` |

Events include bluetooth_on/off, link, unlink, rx_start/stop, tx_start/stop, echo, info, hosts_update, loss, recover, jitter, overrun and cancel with optional task_id. Query GET /api/hosts for the catalog and use target for link. RX and TX default to eight seconds and accept duration_ms from 20 to 180000. TX uses the virtual station identity. Events require a running simulation. Dashboard commands use /api/command and task IDs. Advance the clock after commands in manual mode. Reset clears favorites, tasks and state, retaining the UI language.

Scenarios include introduction, first-setup, bluetooth, reflector-link, echo-test, qso, hosts-update, tasks, network-jitter, buffer-overrun and reconnect. Use N0DEMO and the virtual device for the simulated setup form. The qso scene shows N0CALL, N0DEMO and N0XYZ at 0, 9 and 18 seconds. Virtual frames contain silence.

Stable data-testid values include page-overview, demo-banner, now-talking, current-callsign, reflector-input, link-button, unlink-button, rx-monitor and rx-volume. Other static elements keep their IDs. Wait for visible state before recording since the Dashboard polls every two seconds. Install Playwright and Chromium and run `python -m tests.browser_v089 --video-dir captures` for silent desktop and mobile regression videos. Omit the video option to skip recording.

## RX monitoring

Available only on loopback. Monitoring starts off and never accesses the microphone, records, uploads, or changes TX. It copies nine bytes of network voice after radio delivery without slow data. Input and PCM queues each retain up to ten frames and drop older frames under load. Stream end, disconnect and switch-off flush the queues. Use one browser listener. A four-second read lease stops abandoned browser playback. On Android the service retains native output when the Dashboard closes. Turn it off explicitly to mute it.

No decoder is distributed. Build an approved compatible library and set D75_RX_DECODER to its trusted absolute path on desktop. For Android, locally stage the approved ARM64 libd75rx.so and dependencies in android/app/src/main/jniLibs/arm64-v8a/ before building. Export d75_reset with no arguments and d75_decode taking nine bytes of D-STAR AMBE 3600x2400 and an output buffer for 160 mono 8 kHz signed little-endian 16-bit samples. Return zero on success. The optional scripts/d75rx.cpp adapter targets [mbelib-neo](https://github.com/arancormonk/mbelib-neo) with mbe_decodeDStarDVData. Review the exact API and redistribution rights. Compilation against the real library and speech quality remain unverified. Missing libraries disable the switch.

```bash
c++ -std=c++17 -O2 -fPIC -shared scripts/d75rx.cpp -o libd75rx.so -lmbe-neo
export D75_RX_DECODER="$PWD/libd75rx.so"
```

Adjust the Linux example for the installed linker name and paths. Start at low volume and verify drops, latency and 20 ms pacing on extended RX.
