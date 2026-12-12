[简体中文](history.md) | **English**

# Persistent QSO history and privacy

D75Gateway 0.8.1 records local metadata for completed, accepted network RX and TX streams. A row describes one transmission stream, not a complete two-way QSO or proof that the remote radio heard a transmission. Header-only streams may have zero voice frames; DCS transmits its header only with voice. Local Echo, status announcements, rejected/filtered streams and blocked PTT are not recorded. The database also records acknowledged reflector links, read-only links, explicit unlink/switch, refusal, loss and radio/session disconnection.

## Configuration

Network mode enables history by default, even without the web server. It stores `history.sqlite3` in the writable `--data-dir` (on native Windows, `%LOCALAPPDATA%\D75Gateway`). New POSIX database files use mode 0600; Windows inherits user-profile ACLs. Use private, writable local storage. The database is independent of the existing JSON link state and web settings.

```bash
# Append to the normal network startup command:
--history-days 90
# Or choose a private alternate path:
--history-file /path/to/private/history.sqlite3 --history-days 30
# Disable collection; existing files are not deleted:
--no-history
```

Retention is 90 days by default. `--history-days 0` disables automatic expiration. The writer prunes expired streams and link events on startup and approximately once per day. It does not vacuum the database or securely erase deleted SQLite pages. Stop the gateway before backing up or deleting the database and associated WAL/SHM files; protect all backups and exports. Use an SQLite backup tool for a live database. The application does not store audio, AMBE frames, decoded messages or slow-data payloads, does not upload history, and does not query an external callsign directory. Treat recorded callsigns, times and link history as personal operating metadata.

## Dashboard

Sign in with the existing token. QSO history has callsign (substring), reflector name/module, direction and local-calendar-date filters, 50-row pagination and CSV/JSON export. Persistent Last Heard shows the latest stored RX stream per callsign matching the filters, separately from the live in-memory Last Heard list. Reflector link history filters by target and date. Statistics use rolling 24-hour, 7-day and 30-day windows intersected with the chosen filters; counts are transmissions and not unique two-way contacts. The API also provides distinct callsigns and voice-frame totals.

`duration_seconds` measures elapsed monotonic time from the accepted header until stream termination, potentially including buffering and timeout. `voice_frames` counts accepted real RX frames or successful TX voice sends, excluding inserted silence and headers. Multiply voice frames by 0.02 for an approximate payload duration. End reasons distinguish normal EOT, timeout, interruption, link loss, radio error/loss, buffer overrun, time limit and disconnection. All timestamps are Unix seconds; the dashboard displays local time. Export covers matching QSO rows (not raw audio or link-event rows), newest first, capped at 10,000 records; narrow filters if truncated.

## Read-only HTTP API

All endpoints require the same `Authorization: Bearer TOKEN` header as existing API calls. Use the trusted local dashboard or an SSH tunnel; HTTP is unencrypted. Windows remains loopback-only.

| Endpoint | Result |
| --- | --- |
| `GET /api/history` | QSO rows; `limit` (1–200, default 50), `offset` and `has_more` |
| `GET /api/history/last-heard` | Latest RX per callsign, paginated |
| `GET /api/history/links` | Link events, paginated |
| `GET /api/history/stats` | RX/TX counts, distinct callsigns, elapsed seconds and frames for 1/7/30 days |
| `GET /api/history/export?format=csv` | CSV attachment (or `format=json`) up to 10,000 matching rows |

Filters: `callsign`, `target` (six-character name or seven-character module), `direction=RX|TX`, `from` (inclusive Unix seconds), `to` (exclusive Unix seconds). Link events accept target and time filters only; Last Heard always restricts to RX. Export ignores pagination and signals truncation in `X-History-Truncated` and JSON `has_more`. Invalid filters receive HTTP 400; disabled/unavailable history returns 503. No history mutation or deletion endpoint is exposed.

## Real-time isolation

The radio session only tracks metadata in memory and enqueues completed records with nonblocking bounded queue operations. A background writer owns a SQLite WAL connection, batches inserts, and performs retention. HTTP reads use independent read-only connections; no history SQL executes in the Bluetooth/UDP loop. Storage initialization or write failures are logged and do not disable radio operation. A full queue drops new records rather than delaying audio; the status reports dropped metadata and writer errors. Graceful shutdown attempts to drain the queue; abrupt termination, disk failure or an interrupted process can lose unfinished or uncommitted records. Do not treat this history as a guaranteed compliance log.


## ADIF export (0.8.4)

Choose **Export RX ADIF** in History. The authenticated `/api/history/export?format=adi` endpoint uses the selected callsign, reflector and date filters and the existing 10,000-row export bound. Select All directions or RX; TX-only is rejected. Only RX observations with a valid printable callsign are included, because the metadata does not identify the TX correspondent or confirm a two-way QSO. Review the output before importing it into a station log; do not submit observations for QSL or award credit as confirmed QSOs.

The ADI file uses UTC start/end dates and times, `MODE=DIGITALVOICE`, `SUBMODE=DSTAR`, `PROP_MODE=INTERNET`, `SWL=Y`, and an explanatory comment. No RF band, frequency, grid, signal report, QSL or counterpart is inferred. The DSTAR submode is defined by the [ADIF specification](https://www.adif.org/318/ADIF_318.htm). CSV and JSON still export the original RX/TX stream metadata. Counts for **Most linked (history)** include retained `linked` and `read_only` events only and are not all-time totals if retention pruning is enabled.
