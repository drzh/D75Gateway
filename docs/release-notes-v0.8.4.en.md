[简体中文](release-notes-v0.8.4.md) | **English**

# D75Gateway v0.8.4

## Highlights

- **Compact Web Dashboard:** reduced margins, spacing, row padding and control sizes, responsive desktop columns, scrollable tables with sticky headings, and a persisted Compact/Comfortable browser preference. Touch targets remain large on mobile.
- **Manual Favorites:** drag and drop, top/up/down/bottom controls, optional group-scoped moves, stable edits and ordered JSON import/export. The existing settings array is retained; stale updates from another browser are rejected. Automatic display sorts cannot replace the manual order.
- **History:** most-linked and recent-link sorting from retained successful link events; authenticated ADIF export of RX observations in UTC, using DIGITALVOICE/DSTAR. ADIF is not proof of a confirmed two-way contact. CSV and JSON remain unchanged.
- **Localization:** centralized English and Simplified Chinese interface dictionaries, with unchanged four bundled announcement voices.
- **Compatibility:** unchanged Windows windowed GUI and CLI executables, high-resolution voice timing, protocol handling, background task feedback, default Audio and Hosts, and local-only Windows management. Release automation still produces a draft for review.

## Upgrade

Apply the v0.8.3-to-v0.8.4 patch or use the complete source archive. Stop any running gateway before replacing files. Keep the existing data directory (`%LOCALAPPDATA%/D75Gateway` on Windows) and Web settings, including favorites and history. The saved order requires no migration. After upgrading, build both Windows executables using the existing GitHub Actions workflow; the exact tag `v0.8.4` triggers a draft release.

## Validation and limits

Python offline regression, bundled English-bank tests, authenticated local HTTP tests, JavaScript checks and client logic tests are part of the release validation. Chromium rendering with synthetic responses tests desktop/mobile layout, density, sorting, dragging and language changes without a radio. Live browser access to the local test server was restricted in the development environment; the API was tested independently. Windows EXE construction, real GUI/tray and TH-D75 operation still require CI and hardware validation. No new callsign lookup provider, country/DXCC inference or additional translations are included in this release. No third-party redistribution rights have been independently verified.
