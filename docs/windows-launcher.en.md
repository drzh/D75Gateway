[简体中文](windows-launcher.md) | **English**

# Native Windows launcher

The default Windows executable opens a small Tk window and a private Web management service. All detailed configuration is shared with the Web dashboard. The application can run without a radio connected. The first-run browser prompts for station configuration and explicit Start. Existing valid 0.8.1 settings are loaded and can start automatically when configured to do so.

- Start/Stop control the gateway worker, not the Web listener. Stop may wait for outstanding socket operations or an active bounded Hosts request. Do not force-kill an application that is shutting down normally.
- Open Dashboard and Settings open the local browser using a short-lived one-use login ticket. Copy token provides manual access. Do not share the token or unredacted logs.
- The launcher displays Bluetooth/link status, activity, uptime and process statistics. View Logs shows a bounded recent log; rotating files are stored under the private user data directory.
- Close hides the window when the tray is available. Restore through the tray and choose Exit for graceful shutdown. If tray support cannot initialize, normal window closing exits instead. The primary `D75Gateway.exe` is a true windowed application; it does not open an attached terminal. The separate `D75Gateway-CLI.exe` retains console behavior.

The Windows x64 build bundles Python, Tcl/Tk, optional tray libraries, Dashboard assets and default resource files. End users need no separate Python or third-party gateway software. Pair the radio using Windows Bluetooth Classic settings first. `D75Gateway-CLI.exe --console` retains the legacy console entry; `--console-setup` prompts for console settings. `D75Gateway.exe --setup` opens the graphical launcher without automatically starting the radio. `--gui-check` is a build smoke test, not a hardware test. See [Windows](windows.en.md) and [configuration](configuration.en.md).

The Start with Windows checkbox writes a per-user Run entry only after explicit opt-in and starts the same packaged GUI with `--minimized`. Unchecking removes the entry. Moving the executable requires enabling it again. Check for Updates is a manual HTTPS request to the official GitHub release API; it compares stable version numbers and offers to open the releases page, without downloading or installing anything. COM/SPP is not a second backend; native RFCOMM channel 2 remains the transport. The maintainer reports successful v0.8.5 testing; the v0.8.8 frozen package and radio still need a fresh Windows regression.

The browser header shows **简体中文** and **English** side by side, including the setup page. The saved dashboard language survives launcher restart, independently of the AMBE voice.

## v0.9.1 launcher behavior

Click Demo Mode again to reopen the existing independent demo with a fresh one-use browser ticket. If the demo process exited, a new one starts. The native demo starts with the launcher language. The launcher and tray follow the shared UI language setting; raw technical errors remain untranslated. For local decoder selection see [decoder setup](decoder.en.md).
