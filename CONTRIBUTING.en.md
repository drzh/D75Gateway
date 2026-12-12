[简体中文](CONTRIBUTING.md) | **English**

# Contributing

1. Create a focused branch (`git switch -c feature/name`).
2. Change the smallest relevant module; avoid mixing protocol changes with UI or formatting changes.
3. Add a regression test to the relevant `d75gateway/selftests/` group; run `python3 -m tests.run_offline`.
4. Test with the actual TH-D75 on the affected platforms for changes affecting timing, transport, or audio. Native Windows changes also require the Windows CI/build workflow and hardware checks.
5. Update both `CHANGELOG.md` and `CHANGELOG.en.md`, plus the paired Chinese and English documentation. Preserve localized interface and voice strings. Keep existing CLI and JSON schema compatibility unless a migration is documented.
6. Review `git diff` for credentials, call signs, Bluetooth identifiers, packet captures, and audio resources before committing.

Do not commit real radio captures, private configuration, access tokens, D75Link binaries, local history databases or unapproved third-party AMBE banks. The maintainer-supplied default assets are the explicit tracked exception. Obtain appropriate permissions before adding or distributing external code and audio. Public release licensing is not yet selected.
