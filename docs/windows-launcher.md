# Native Windows launcher

The default Windows executable opens a small Tk window and a private Web management service. All detailed configuration is shared with the Web dashboard. The application can run without a radio connected. The first-run browser prompts for station configuration and explicit Start. Existing valid 0.8.1 settings are loaded and can start automatically when configured to do so.

- Start/Stop control the gateway worker, not the Web listener. Stop may wait for outstanding socket operations or an active bounded Hosts request. Do not force-kill an application that is shutting down normally.
- Open Dashboard and Settings open the local browser using a short-lived one-use login ticket. Copy token provides manual access. Do not share the token or unredacted logs.
- The launcher displays Bluetooth/link status, activity, uptime and process statistics. View Logs shows a bounded recent log; rotating files are stored under the private user data directory.
- Close hides the window when the tray is available. Restore through the tray and choose Exit for graceful shutdown. If tray support cannot initialize, normal window closing exits instead. The console-compatible executable may briefly display a console at startup.

The Windows x64 build bundles Python, Tcl/Tk, optional tray libraries, Dashboard assets and default resource files. End users need no separate Python or third-party gateway software. Pair the radio using Windows Bluetooth Classic settings first. `--console` retains the legacy console entry; `--console-setup` prompts for console settings. `--setup` opens the launcher without automatically starting the radio. `--gui-check` is a build smoke test, not a hardware test. See [Windows](windows.md) and [configuration](configuration.md).

Windows login autostart and automatic application update checking are not implemented. COM/SPP is not a second backend; native RFCOMM channel 2 remains the transport. The 0.8.2 desktop and frozen package require actual Windows validation.
