[简体中文](hosts.md) | **English**

# Managed host lists

Default HTTPS source order (each base URL serves `DPlus_Hosts.txt`, `DExtra_Hosts.txt` and `DCS_Hosts.txt`):

1. `https://www.pistar.uk/downloads/`
2. `https://hosts.pa7lim.nl/hosts/bluedv/` ([PA7LIM published host-list locations](https://www.pa7lim.nl/dstar-hosts-files/))

Each request identifies itself as D75Gateway. The downloader tries the next source on HTTP errors (including 403), invalid content or suspicious shrinkage. These are candidate sources, not guaranteed live mirrors. If access is denied, do not impersonate another client or bypass access controls. Use an authorized local copy or another authorized source instead. Override the defaults with repeatable `--hosts-source HTTPS_BASE` arguments on the gateway, resource importer or maintenance CLI. HTTPS redirects must remain HTTPS; no credentials or query strings are accepted in base URLs.

Only reflector address resolution changes, not the D-STAR protocols or module selection.

## Fresh setup or migration

The bundled v0.8.1 catalog seeds missing internal tables and their supplied upstream baselines at startup. Existing operator files take priority. Use `resource_setup --install-defaults` for explicit seeding or the existing import options to migrate a custom installation before starting. The network runner can still import missing valid tables from known local paths when packaged defaults are absent. If the local catalog contains usable records and the requested CLI reflector, startup continues immediately, even if some tables are missing; an enabled updater schedules a background refresh. If no usable catalog or requested target is available and tables are missing, startup attempts a synchronous bootstrap. If that fails, import local lists or omit the explicit target when a partial usable catalog exists. The bundled catalog supports offline bootstrap for its listed names; installs without a usable seed need local files or a successful download. Existing valid files are not overwritten by the missing-only download.

```bash
python3 -m d75gateway.resource_setup --download-missing
python3 -m d75gateway.resource_setup --check
```

## Refresh and overrides

For periodic updating the default is 24 hours for project-local `resources/hosts` (or `--data-dir`). `--hosts-update-hours 0` disables periodic updates but leaves startup fetch and manual web refresh available for the internal directory. `--hosts-offline` disables all automatic/web fetches. An explicitly specified `--hosts-dir` is treated as an external directory and is not changed unless the operator opts in with `--hosts-update-hours` (1–720 hours). Keep host data private and writable. On Pi-Star's read-only root, use a separately writable data directory rather than remounting from the gateway.

The authenticated dashboard includes the **Refresh hosts** button. It schedules one background job; the old catalog is kept until all downloads validate. The runner swaps the in-memory snapshot; current sessions are not forcibly relinked, and a removed active/desired entry is temporarily retained for this process. Newly linked sessions use refreshed entries. A connection's existing remote address is not changed mid-session. On startup, an unavailable saved target is handled by existing fail-closed state logic. The dashboard displays unique supported reflector names by prefix, last successful refresh time, per-table source URLs and errors. Successful refresh metadata is stored in `.refresh.json`. The authenticated dashboard can change the current process schedule (0 or 1–720 hours). This does not persist across restart; use the CLI to set a persistent startup choice. Failed periodic refreshes retry after at most one hour while periodic updating is enabled.

Alternatively, stop the gateway and run the maintenance CLI:

```bash
python3 -m d75gateway.host_update --missing-only
python3 -m d75gateway.host_update
# Optional: --hosts-dir /path/to/private/hosts
```

`dplus.local.txt`, `dextra.local.txt`, `dcs.local.txt` in the same directory are explicit operator overrides, e.g. `XLX002 your-verified-host.example` in `dcs.local.txt`. Use actual verified addresses; the example is not a real reflector. Overrides are read immediately on catalog load; refresh or restart after editing to apply them to a running process. If a custom name is also in two transport tables, existing XLX DCS-first policy or explicit `--xlx-protocol` still applies.

On the first refresh of imported lists with no previous upstream snapshot, all existing differences are conservatively preserved (including old addresses), because the updater cannot distinguish operator edits from stale upstream data. Future refreshes compare with `.upstream/` to update unchanged upstream records and preserve edits. To remove a local override, remove its line in both the corresponding `.local.txt` and merged table, then refresh. The `.previous/` directory keeps one exact previous copy of each rewritten table. Back up the entire hosts directory including dot-directories before modifying it; restore while the gateway is stopped. Recognized alphanumeric host records and metadata columns are retained in normalized output, but the existing radio command grammar is still decimal three-digit IDs. Old free-form comments are retained in `.previous/`, not the normalized current file.

Network failures, malformed lists, empty lists, oversized responses and major shrinkage relative to the last upstream copy are rejected before publication. An update lock prevents concurrent refresh processes. Writes are atomic per file (not a multi-file transaction); storage failures can leave a partially updated set on disk, while the active gateway keeps its previous in-memory snapshot. The first migration intentionally errs on the side of preserving local values. The supplied host snapshot is shipped in v0.8.1; server reachability is not inferred from presence in a host list. The original tables remain immutable; only local runtime copies are refreshed. See [resource details](resources.en.md).

## Explicit Web overrides (0.8.3)

The Hosts page adds, edits and removes explicit overrides stored in the writable `hosts/overrides.json`. A record is keyed by the six-character reflector name, with `protocol` and `address`. REF uses DPlus, XRF uses DExtra, DCS uses DCS, and XLX may explicitly select DCS or DExtra. The respective protocol ports remain fixed. Use a verified IPv4 address or DNS hostname. Import merges validated JSON records; export produces a backup of these explicit overrides, not the downloaded catalog. The maximum is 500 records. Older `.local.txt` files are unchanged. Removing an explicit override reveals the underlying table and any legacy local override; it does not delete an upstream listing.

While running, an edit is processed by the same serialized background worker used for refreshes. The task completes only when the catalog is applied. Stopped managed instances edit and reload the catalog on an HTTP worker. Editing is available even when online refreshes are disabled. Do not edit files concurrently outside the application. Active/desired names that disappear from the new catalog can be retained for recovery until a subsequent catalog reload or restart; active link endpoints are not switched mid-stream. Existing connections retain their current transport and address until explicitly relinked. DNS and actual reflector connectivity are not inferred from successful validation.
