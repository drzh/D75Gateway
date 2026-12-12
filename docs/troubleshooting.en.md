[简体中文](troubleshooting.md) | **English**

# Troubleshooting

- Windows Bluetooth error 10050: ensure the adapter is enabled and not passed through to WSL. Stop other radio clients. Socket creation alone does not prove a radio connection.
- Error 10051: check radio mode, address, and pairing on both ends. When switching a single adapter between WSL and Windows, stale pairing keys are a possibility. Remove the stale device association on both ends and pair again. Do not reset the radio unnecessarily. A working Bluetooth serial port is not required for the RFCOMM backend.
- Receive interruptions: use the retained Windows timing fix and inspect overrun and frame interval counters during a long stream. Do not increase playback speed or blindly enlarge the buffer.
- Web access: the manager listens on loopback even when the radio is stopped. Use the private token; for a remote Linux host tunnel the port over SSH. Check port conflicts and avoid public HTTP exposure.
- Missing voice/host files: bundled defaults seed missing resources without replacing user files. Check resource paths and write permissions. See [resources](resources.en.md).
- Diagnostics: stop the worker before testing a separate Bluetooth connection with `D75Gateway-CLI.exe --bluetooth-check ADDRESS`. Inspect `gateway.log` in the private data directory. Review logs for personal data before sharing.
