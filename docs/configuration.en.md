[简体中文](configuration.md) | **English**

# Managed configuration

The Windows launcher and `python -m d75gateway --web-ui` share the same private configuration and loopback management server. The existing direct CLI remains available; its explicit options are not silently replaced by managed settings.

```bash
python3 -m d75gateway --web-ui --data-dir "$HOME/.local/share/d75gateway"
```

Open the printed URL and authenticate with the token from the printed private token file. On remote Linux, use an SSH tunnel, not public HTTP exposure. Options include `--web-port`, `--no-auto-start` and `--open-browser` (when a browser is available). Use the same data directory on later runs. A single instance owns each directory. If a second process uses the same TCP port, stop it or choose a different port.

## First use

1. Open Settings, enter your authorized callsign, the radio's Bluetooth Classic address and optional startup reflector. On Windows choose a cached paired device or enter the address manually. Pair in the operating system first. RFCOMM channel 2 is fixed.
2. Choose whether to enable network TX. The default is receive-only. Save, then Start. The Web server remains available even when the radio is disconnected or stopped.
3. Use Stop before changing station configuration. Saving configuration does not transmit or start the radio. Start applies it without restarting the application.
4. Set voice, announcement mode, interface language and favorites using the existing dashboard controls. Old generic Mandarin preferences migrate to an explicit available bank.

`config.local.json` stores station choices; `web.json` stores favorites and voice preferences; `ui-language.json` stores the managed application's UI language independently of station configuration; `state.json` stores link intent. Existing 0.8.1 launcher settings are accepted. Auto-connect means start the gateway when the application is launched, not when Windows logs in. Disable Restore last link to ignore stored link intent and use the startup reflector. An empty reflector is allowed. Explicit unlink and refusal semantics are preserved when restoring intent. History retention and host schedule are persisted in station settings; the live Hosts schedule control changes the current run only. History is local metadata only and can be disabled. Old history remains on disk until deliberately removed.

Use Export/Import to transfer station settings; exports omit access tokens and disable TX. Imports also disable TX, requiring explicit reauthorization. The configuration still contains callsign and device address, so keep it private. Reset restores editable defaults; save explicitly. Corrupt configuration is reported, with the original preserved and backed up upon repair. Do not edit live runtime JSON by hand.

The manager binds `127.0.0.1` only. The native launcher exchanges a short-lived one-use ticket for local browser access; Copy token supports manual login. Protect the data directory. Do not forward its HTTP port to the public Internet. No Web PTT is provided. Linux headless mode has no desktop dependency.

Choose **简体中文** or **English** in the header, even before station setup. The language is saved by the authenticated manager and survives worker, app and OS restarts when the data directory is retained. Existing valid `web.json` language values migrate on first startup; no saved preference means Chinese. Unauthenticated selection stays in the browser until login. Failed saves are reported. The direct CLI Web path persists its language in its Web settings file (default `DATA_DIR/web.json`); it is separate from the managed preference.
