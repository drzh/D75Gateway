[简体中文](monitoring.md) | **English**

# System and voice diagnostics

The System page reports process/system CPU, memory, operating system, uptime, disk availability and history database size. The background sampler runs approximately every two seconds, retaining 60 recent samples. Temperature is available only where a trustworthy operating-system sensor is exposed; unavailable fields are shown as N/A. Process CPU is normalized by available logical processors. The application and radio lifetimes are separate.

Network counters are diagnostic observations for the current gateway run and reset when Start creates a new worker. RX frames are observed at the stream handler, accepted frames pass its sequence policy, TX frames are forwarded to the reflector, and played frames are handed to the radio transport. Small sequence gaps concealed by the existing playout policy contribute to estimated missing frames. Duplicate candidates and ambiguous jumps are counted separately. Wraparound, packet reordering, link changes and dropped streams mean this estimate is not an end-to-end loss measurement. Arrival jitter is a smoothed difference from the expected frame spacing. Frame interval is measured at the RX scheduling/send boundary, not at the speaker. Buffer depth, peak, overrun/underrun episodes and reconnect counts help identify local playback pressure. RTT is N/A until a protocol-specific, correlated measurement is implemented. No probing traffic is added.

The Windows timing fix uses the high-resolution performance counter and bounded scheduling without catch-up bursts. Metrics do not adjust voice timing or enlarge the existing buffer. File logging, database operations and system sampling stay outside the voice loop. A healthy-looking counter does not establish actual audio quality; listen to a sustained radio transmission when testing.


## Recent browser samples and diagnostic export (v0.8.5)

The System page plots buffer depth and observed arrival jitter using up to 60 samples from normal dashboard status polling (approximately two-second intervals while active). The samples live only in the open browser tab, are cleared when stopped, restarted or signed out, and are not a persistent quality log. Jitter and inferred missing frames remain estimates; no network probe is sent. Bluetooth guidance describes the reported state and common checks, not a confirmed cause of a failure.

Export diagnostic report produces a local JSON file containing allowlisted numerical metrics, status enums, OS family and software version, plus the bounded browser sample series. It excludes callsigns, Bluetooth MACs, reflector identities, host/IP addresses, paths, tokens, logs, task details, configuration and QSO history. Review the report before sharing it. No automatic upload or external callsign service is used.
