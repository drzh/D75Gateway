[简体中文](release-notes-v0.8.3.md) | **English**

# D75Gateway v0.8.3

This release improves everyday reflector management and the native Windows desktop experience while preserving the previously validated high-resolution voice timing fix.

## Highlights

- **Console-free Windows GUI:** `D75Gateway.exe` is a windowed application. `D75Gateway-CLI.exe` keeps all diagnostic and console functions. Both include the default audio and host resources. The GUI has early startup logging, tray controls, and explicit graceful exit.
- **Actual task outcomes:** The dashboard shows queued, running, completed, failed, cancelled and timed-out operations independently. Link completion requires protocol confirmation; voice preview completion follows local packet delivery; host updates complete after catalog application. Start and Stop reflect worker transitions, not merely accepted requests.
- **Reflector management:** Search by name and protocol, select modules, group and edit favorites, export/import favorites, and reconnect to recently confirmed targets.
- **Host overrides:** Add, edit, delete or import/export explicit local host addresses, including XLX DCS/DExtra selection. Edits do not rewrite bundled resources or disrupt active streams.
- **Desktop utilities:** Opt-in startup with Windows, minimized launch, data folder access, a tray status tooltip, original application icon, and a manual version check.
- **Release workflow:** Tag-triggered native builds, PE subsystem checks, source and wheel packaging, checksums and automatic draft release creation. Includes the prior Python 3.9 HTTP cleanup, Ubuntu runner and Node.js action updates.

## Upgrading

Keep the existing `%LOCALAPPDATA%\D75Gateway` folder or Linux data directory. Stop the old gateway before applying the upgrade. Use the graphical EXE for ordinary use; switch command-line shortcuts to `D75Gateway-CLI.exe`. Existing voice packs, history, station configuration and custom host tables are retained. Network TX remains opt-in; Windows Web management remains loopback-only with token authorization.

## Validation and limitations

Offline tests exercise the protocol, task, storage and mock hardware paths. The Windows EXE build, actual desktop/tray behavior and radio operation require Windows CI and physical verification. Ports remain fixed by protocol, not arbitrary per host; host presence is not a reachability test. There is no automatic software installation, COM/SPP backend, active reflector probing or historical connection-duration dashboard in this release. Review the default resource redistribution rights and `NOTICE.md` before publishing the draft.
