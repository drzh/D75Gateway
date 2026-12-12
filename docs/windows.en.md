[简体中文](windows.md) | **English**

# Native Windows preview (Windows 10/11, x64)

D75Gateway 0.8.6 retains the experimental native Windows backend and a build recipe for a portable `D75Gateway.exe`. It uses the Windows Bluetooth Classic stack through CPython's Winsock RFCOMM support. WSL, usbipd-win, BlueZ, a virtual COM port, PyBluez and an installed Python interpreter are not required by the packaged executable. The build itself uses Python 3.12 and PyInstaller on a Windows build machine.

**Status:** The maintainer reports that the 0.8.1 native connection and timing hotfix passed physical tests. The maintainer reports that v0.8.5 passed hardware testing. The v0.8.6 executable and hardware must be checked separately. The Windows build recipe and hardware compatibility are not certified until the Windows CI job and physical TH-D75 tests pass. Windows ARM64, BLE-only adapters and macOS are not covered.

## Obtain the executable

The repository's **Native Windows executable** GitHub Actions workflow builds and smoke-tests an x64 executable on a Windows runner. Open Actions, select the workflow, choose Run workflow on the default branch, and download the `D75Gateway-Windows-x64` artifact after a successful run. Extract the artifact. It contains the graphical `D75Gateway.exe`, console `D75Gateway-CLI.exe`, this guide, dependency notices and SHA-256 checksums. Manual builds remain artifact-only; a matching version tag also prepares a draft release. The binary is not code-signed; verify the source and hash before use. Do not disable security software or bypass an unexpected warning.

For a developer build on Windows with Python 3.12 x64 installed:

```powershell
python -m tests.run_offline
powershell -ExecutionPolicy Bypass -File .\scripts\build_windows.ps1
```

The execution-policy option is scoped to that PowerShell process; the script does not change machine policy. Inspect the script before running it. Build tools are not required on the end-user PC. Output is `dist\D75Gateway.exe` and `dist\D75Gateway-CLI.exe`. Both executables are configured to embed the four supplied default voice banks and the initial host catalog, not private runtime data. Check the packaged dependency notices and project licensing before publicly redistributing the binary.

## Pair and start

1. Stop the existing Linux/WSL gateway or other software using the radio. If the Bluetooth adapter is currently attached to WSL, return it to Windows with `usbipd detach --busid YOUR_BUSID`. This one-time migration command is not required for native operation.
2. In Windows Settings, open Bluetooth & devices and pair the TH-D75. Make sure its Bluetooth Classic capability is available, and put the radio into Bluetooth Reflector Terminal Mode. No outgoing virtual COM port is required.
3. Double-click `D75Gateway.exe`. The native launcher starts a private local Web server. First launch opens the setup page in the default browser; select a cached paired radio or enter its Bluetooth address, your authorized callsign, and an optional startup reflector. Network TX is off until explicitly enabled. Save, then start the gateway.
4. Open Dashboard in the launcher at any time, including when the radio is stopped. Its short-lived login ticket is exchanged for a session token. Use Copy token and enter it manually if automatic login fails. Stop releases the radio while retaining management access. Closing the window hides it when the tray is available; use Exit to shut down the application. See [launcher](windows-launcher.en.md) and [configuration](configuration.en.md).

First launch copies the bundled voice pairs and host tables into the writable user folder. Existing files are preserved. No TTS tools, codec or initial host download is needed for a listed reflector. If a voice pack is missing, speech-free operation remains supported. Listen-only is recommended for initial testing.

## Data and migration

The default writable directory is `%LOCALAPPDATA%\D75Gateway`:

```text
D75Gateway/
  audio/               # installed AMBE + INDX pairs
  hosts/               # managed host tables, local overrides, snapshots
  config.local.json    # private launcher choices
  state.json           # link intent
  web.json             # favorites and voice settings
  ui-language.json     # managed UI language
  web.token            # private access token
  history.sqlite3      # local QSO and link metadata
  gateway.log          # rotating private log
  launcher.lock        # single-instance coordination
```

Install missing default resources by starting the executable or running `D75Gateway-CLI.exe --resources --install-defaults`. If migrating from Linux/WSL, stop both gateways and copy the contents of the previous `d75gateway/resources/audio/` and `d75gateway/resources/hosts/` into the corresponding Windows folders. Include custom host override and upstream metadata files. Do not publish mutable local resources, history, local configurations or tokens. Voice pairs generated for RC1/RC2 can be reused without re-encoding. Windows uses inherited user-profile ACLs, not POSIX chmod. Keep the data directory in your own private profile, not on a shared drive. Restart the app after adding voice packs.

The launcher does not install services, drivers, firewall rules or scheduled tasks. It does not require elevation for normal operation. Some Windows installations may display firewall or Bluetooth permission prompts; review them rather than granting unnecessary public network access. A working Windows Bluetooth Classic adapter and compatible driver, a paired radio, and internet access for reflector operation are still required.

## Commands (PowerShell)

```powershell
.\D75Gateway-CLI.exe --version
.\D75Gateway.exe --setup
.\D75Gateway-CLI.exe --console
.\D75Gateway-CLI.exe --console-setup
.\D75Gateway-CLI.exe --gui-check
.\D75Gateway-CLI.exe --bluetooth-check
.\D75Gateway-CLI.exe --bluetooth-check 00:11:22:33:44:55
.\D75Gateway-CLI.exe --hosts --missing-only
.\D75Gateway-CLI.exe --resources --install-defaults
.\D75Gateway-CLI.exe --resources --check
.\D75Gateway-CLI.exe --help
```

The Bluetooth check without an address only creates a socket; with a real address it connects to RFCOMM channel 2 and closes it without sending audio or network traffic. Stop the gateway before checking an already paired radio. If no Bluetooth controller is present, the socket test may fail. Resource checking retains the stricter legacy checks for two English voice packs and all host lists, even when the launcher can run without speech.

All normal gateway CLI options are also accepted, e.g. an independent local Echo test without network mode or installed voice packs:

```powershell
.\D75Gateway-CLI.exe --callsign N0CALL --address 00:11:22:33:44:55 --allow-no-audio --run
```

Use your real callsign/address when testing. For an explicit persistent startup target, use the documented `--force-reflector` along with `--state-file` and `--reflector`; the launcher normally honors saved link intent, including explicit unlink. `--setup` opens the GUI and Settings without automatically starting the radio. `--console` and `--console-setup` preserve the older console workflow. Saved link intent is used only when Restore last link is enabled. For a corrupt launcher configuration, back up and remove only `config.local.json` to re-enter the setup wizard. A corrupt or non-private token should be replaced deliberately, not silently overwritten.

The executable includes the interpreter, standard library, Tcl/Tk, tray dependencies, dashboard assets and default resources. PyInstaller one-file mode extracts its own runtime to a temporary directory during startup. Mutable settings and host updates remain in the separate user data directory. TTS/FFmpeg/xombe are optional development tools for creating speech packs, not part of the executable. The `--voice-preview` subcommand can play an already prepared D-STAR sample without encoding tools.

## Implementation and testing

- Native CPython `socket.AF_BLUETOOTH` / `socket.BTPROTO_RFCOMM`, remote channel 2, no external Bluetooth bridge.
- Named Windows kernel mutex for radio ownership, CRT file lock for host refresh; Linux retains its existing abstract socket and `flock` mechanisms.
- Winsock `select()` cannot mix sockets from different service providers. Poll each provider independently with a bounded radio wait, using the validated high-resolution `perf_counter()` Windows timing hotfix and retaining the 50 ms header / nominal 20 ms voice scheduling. Actual Windows scheduling and audio quality require physical measurement; no catch-up bursts are introduced.
- State and dashboard settings use same-directory atomic replacement and file flush. The additional POSIX directory fsync is omitted on Windows; power-loss metadata durability is not asserted there.
- Optional speech-free startup is explicit (`--allow-no-audio`); never transmit synthetic test frames as status audio. Existing valid voice banks still work.

Validation order: Windows Actions offline tests and executable smoke tests, native socket check, radio connection check, local Echo, web authentication and local speech preview, each supported reflector in receive-only mode, authorized TX, reconnect/recovery, repeated startup and graceful shutdown. Confirm voice pacing and quality on the actual TH-D75 before describing Windows as stable. Test with no installed Python on a clean Windows machine.

References:
- https://learn.microsoft.com/en-us/windows/win32/bluetooth/bluetooth-and-socket
- https://learn.microsoft.com/en-us/windows/win32/bluetooth/bluetooth-and-connect
- https://learn.microsoft.com/en-us/windows/win32/api/winsock2/nf-winsock2-select
- https://pyinstaller.org/en/stable/

Persistent history is enabled by default in network mode. The dashboard and exports remain loopback-only; see [history and privacy](history.en.md). Use normal CLI options including `--no-history`, `--history-days` and `--history-file` for explicit configurations.

The graphical executable is linked as a GUI-subsystem PE file, not a console executable with a hidden window. Closing an unrelated terminal should not terminate it. `--minimized` starts the packaged GUI in the tray (or minimized if tray initialization is unavailable). Test both Explorer launch and launch from PowerShell/Windows Terminal, close that terminal, and confirm that an active gateway stays online. `D75Gateway-CLI.exe` intentionally remains attached to its console for diagnostics. Startup errors are recorded in `launcher-startup.log` under the private data folder; operational logs remain in `gateway.log`.

The dashboard defaults to Chinese on a new installation and displays **简体中文 | English** in its header. Choose English once; the selection is saved in the user data directory independently of the radio and voice settings. Valid legacy preferences are retained on upgrade.
