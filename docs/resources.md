# Runtime resources

`d75gateway/resources/hosts` contains `dplus.txt`, `dextra.txt`, and `dcs.txt`.
`d75gateway/resources/audio` contains `en_US.ambe`, `en_US.indx`, `en_GB.ambe`,
`en_GB.indx`, and any optional complete Chinese voice pairs. HTML/CSS/JS are already
packaged source files under `d75gateway/web/assets/`.

## Initialize and import once

To create the private resource directories without downloading or importing:

```bash
python3 -m d75gateway.resource_setup --init-dirs
```

The network runner also attempts to import missing valid host tables from known local paths before using HTTPS.

From a writable extracted project directory:

```bash
python3 -m d75gateway.resource_setup
python3 -m d75gateway.resource_setup --check
python3 -m d75gateway --callsign N0CALL --self-test
```

The importer searches migrated `/opt/d75gateway/hosts`, old `/opt/d75link/hosts`,
then `/usr/local/etc/ircddbgateway` and `/usr/local/etc` (including the Pi-Star
`DPlus_Hosts.txt`, `DExtra_Hosts.txt`, `DCS_Hosts.txt` names). Prefer the migrated
copy to retain user-specific XLX records; optionally specify `--hosts-from DIR`.
English banks can come from `--audio-from DIR`; optional Mandarin banks from
`--voices-from DIR` (default `/tmp/d75-voices`). The tool validates the required
input before copying, does not overwrite existing files, does not download
anything unless `--download-missing` is explicitly supplied, and does not modify services or the Pi-Star configuration. Each file
is published atomically; an interrupted multi-file import may need rerunning;
repair an incomplete existing voice pair manually before retrying. `--check`
checks record availability and AMBE format/index coverage, not DNS reachability,
server availability, or actual speech quality. Host records are copied verbatim.

After successful import, normal operation needs no D75Link assets or Pi-Star AMBE
paths. The public source archive contains no real AMBE banks or host snapshots. Import
English banks from an authorized existing installation and import Hosts locally
or use `--download-missing` on a connected WSL/Linux host. See [managed host lists](hosts.md). Existing `--hosts-dir`, `--audio-dir`, and `--voice-dir` remain
explicit overrides. An alternative data directory can be chosen with `--data-dir`
in both commands, e.g. for a pip-installed, read-only package.

Once imported, the entire project directory is portable across compatible Linux
hosts. For a private asset-only backup:

```bash
tar -czf /tmp/d75gateway-private-resources.tar.gz -C d75gateway resources
```

The above archive contains local host records and speech assets; do not publish it.
Git ignores the data folders. Source-only releases and ordinary wheels intentionally
exclude third-party voice/host data. Do not include secrets, personal settings,
state or captures in a source release. Token and state file paths remain explicit;
this version does not install services, change firewall rules, or remount disks.
The OS, Python 3.7+, Linux Bluetooth RFCOMM/BlueZ, and paired radio are still needed.
TTS/FFmpeg/xombe are optional build-time tools, not gateway runtime dependencies.

Hosts source reference: https://github.com/AndyTaylorTweet/Pi-Star_Binaries_sbin/blob/master/HostFilesUpdate.sh
