# Testing and release

## Local regression (no hardware)

```bash
python3 -m tests.run_offline
node --check d75gateway/web/assets/dashboard.js
```

The runner creates temporary synthetic AMBE bytes, runs the 56 gateway tests for each English language, runs the voice builder self-test, and executes the standalone preview, resource, v0.8 and RC2 unit tests. Synthetic bytes are not real speech and must not be played on a radio. Tests use no public reflector or live TTS. HTTP failover tests use controlled responses, not a public host download service.

The installed self-test entry point can also validate actual English assets:

```bash
python3 -m d75gateway --callsign N0CALL --audio-dir /usr/local/etc/ircddbgateway --language en_US --self-test
python3 -m d75gateway --callsign N0CALL --audio-dir /usr/local/etc/ircddbgateway --language en_GB --self-test
```

| Gateway test group | Tests per English bank |
|---|---:|
| Local MMDVM / Echo | 9 |
| REF / DPlus | 11 |
| Multiple protocols | 13 |
| Automatic recovery | 13 |
| Web / HTTP | 10 |
| Total | 56 |

`--self-test` uses assertions. Do not run tests with `python -O`.

## Hardware and network regression

1. Start on Pi-Star or WSL with the existing working voice banks and host lists. Begin in listen-only mode.
2. Verify startup announcements, Echo, Info and Unlink. Check REF, XRF, DCS and XLX reception.
3. On authorized reflectors, enable TX and test two-way voice; verify read-only restrictions and local announcement isolation.
4. Test Bluetooth and network interruptions, recovery, persisted link intent and explicit unlink across a restart.
5. Verify both dashboard languages, authentication, saved settings, favorites and link/unlink. Playback should not preempt an active call.
6. Test real Mandarin assets, fallback to English, preview and compact timing. Synthetic tests cannot validate speech quality.
7. Test live host downloads with a writable backup copy of the host directory. Verify source reporting, fallback, custom overrides, per-prefix counts and failure handling. Check that a partial usable catalog starts without synchronous download, and that a refresh does not interrupt an active session. Test the manual-only interval and fully offline mode separately.
8. Stop the gateway and restore any previously active service only if needed. Never run two gateways against the same radio.

## Git and release

Use a focused branch per feature. Run offline regression before committing. Add tests and document any compatibility impact of protocol, voice timing, state schema or HTTP API changes. Keep all repository documentation and release notes in English; localized interface and voice strings remain supported.

GitHub Actions runs synthetic fixtures and a JavaScript syntax check. The local release checks are not a hosted CI run. Grammar compatibility with Python 3.7 does not establish actual runtime compatibility on Python 3.7 or ARM32. Public host download access, radio tests and regenerated speech quality must be verified independently of the offline test suite.
