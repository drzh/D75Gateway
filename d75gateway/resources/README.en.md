[简体中文](README.md) | **English**

# Bundled and local runtime resources

`defaults/audio/` and `defaults/hosts/` are maintainer-supplied seed resources. `defaults/hosts/upstream/` preserves the supplied upstream reference tables. `audio/` and `hosts/` beside this file are writable runtime copies and are ignored by Git. On Windows the writable copies are under the user profile instead.

Run `python3 -m d75gateway.resource_setup --install-defaults` to install missing defaults or `--check` to validate installed resources. Normal gateway startup installs missing defaults automatically. Existing local voice pairs and host overrides are not replaced.

Do not commit local history, credentials, captures, generated work files or mutable host data. See [runtime resources](../../docs/resources.en.md) and [redistribution notice](../../NOTICE.en.md).
