[简体中文](resources.md) | **English**

# Runtime resources

## Bundled defaults and writable data

The supplied default assets are tracked in `d75gateway/resources/defaults/`:

- `audio/`: `en_US`, `en_GB`, `zh_CN_female`, `zh_CN_male`, each with `.ambe` and `.indx` files.
- `hosts/`: `dplus.txt`, `dextra.txt`, `dcs.txt`; `hosts/upstream/` contains the matching upstream reference snapshots supplied by the maintainer.

The original AMBE pairs and host tables are preserved byte-for-byte. The runtime supports 3,010 unique decimal reflector names in this snapshot (755 REF, 755 XRF, 752 DCS, 748 XLX); additional alphanumeric entries are retained in the supplied files but are not selectable by the current radio command grammar. The supplied tables contain three names resolving to the same private IPv4 address; those entries may not be publicly routable. Some entries may also be stale; presence is not a reachability guarantee. The packaged snapshots do not include `.refresh.json`, `.previous/` or `.update.lock`. Seven differences between the active and upstream tables are preserved by the existing override policy.

Defaults are copied into the writable `DATA_DIR/audio/` and `DATA_DIR/hosts/` on first use, not modified in place. Linux source runs default to `d75gateway/resources/`; Windows uses `%LOCALAPPDATA%\D75Gateway`. On read-only installations or system-installed Python packages, use a writable `--data-dir`. Existing voice pairs, host files and upstream snapshots are not overwritten. An incomplete existing voice pair requires manual repair; the gateway will not mix it with a different release. Explicit `--audio-dir` and `--hosts-dir` are not seeded automatically.

```bash
python3 -m d75gateway.resource_setup --install-defaults
python3 -m d75gateway.resource_setup --check
python3 -m d75gateway --callsign N0CALL --self-test
```

The no-argument resource setup also installs defaults. `--init-dirs` only creates empty directories; `--check` only validates existing resources without modifying files. The gateway automatically seeds defaults during normal runs, including `--hosts-offline`. For a known bundled target, a first-run download is unnecessary. Host updates are enabled by default and operate on the writable copy; see [managed host lists](hosts.en.md).

## Existing installations and custom data

Stop the old gateway before migration. Copy your previous `audio/` and `hosts/` directories including any `.local.txt` and `.upstream/` files to the new writable data directory before installing defaults. Your existing banks and custom entries then take priority. Use `--hosts-from DIR`, `--audio-from DIR`, or `--voices-from DIR` for explicit imports; `--download-missing` is available for authorized HTTPS sources. Explicit imports retain their original validation and no-overwrite behavior. A separate `--voice-dir` can supply optional voice packs.

`--check` validates file format and token coverage, not DNS reachability, AMBE sound quality or distribution permissions. Each file is published atomically, but the collection is not a single transaction; back up existing data and repair partial pairs manually after an interrupted import.

## Privacy and redistribution

The immutable defaults are included in the source and configured package/build data. Mutable `audio/`, `hosts/`, SQLite history, local state, tokens, generated TTS work files and captures must not be committed. Back up mutable data privately. The maintainer supplied the default banks and tables; their third-party redistribution permissions have not been independently verified. See [NOTICE](../NOTICE.en.md) before publishing them or a frozen executable containing them. TTS/FFmpeg/xombe are not runtime requirements. Windows uses the native Bluetooth stack; Linux requires Python 3.7+ and Bluetooth RFCOMM.

Hosts source reference: https://github.com/AndyTaylorTweet/Pi-Star_Binaries_sbin/blob/master/HostFilesUpdate.sh
