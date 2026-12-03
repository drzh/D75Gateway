# Automated release workflow

Run the offline tests and confirm the main branch CI is green. The package version in `pyproject.toml` and `d75gateway/__init__.py` must agree with the exact stable tag. For this release:

```bash
git push origin main
git tag -a v0.8.4 -m "Release D75Gateway v0.8.4"
git push origin v0.8.4
```

The **Native Windows executable** workflow runs the native offline regression, builds and smoke-tests both EXEs, and uploads `D75Gateway-Windows-x64`. The release job validates the tag, runs Linux offline tests and JavaScript checks, verifies the Windows checksums, builds the wheel and source archive, and creates a draft GitHub Release containing:

- `D75Gateway-Windows-x64.zip` (windowed GUI and console CLI, documentation and dependency notices)
- `D75Gateway-v0.8.4-source.zip`
- `d75gateway-0.8.4-py3-none-any.whl`
- `SHA256SUMS.txt`

The job uses repository-scoped `GITHUB_TOKEN` only, with `contents: write` confined to the release job. Manual workflow dispatch remains artifact-only. A mismatched tag fails release validation; a published release is never overwritten. The draft may be refreshed by rerunning its workflow. If the repository restricts Actions release permissions, an administrator must allow this workflow to create releases.

Review the draft, physically test the Windows GUI/tray and radio, review dependency notices and confirm redistribution rights for bundled AMBE and host resources before publishing. The workflow intentionally does not automatically make the draft public. The EXEs are not code-signed.
