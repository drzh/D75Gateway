# Dashboard density and favorite ordering

## Layout

Compact is the default density in all six pages. Desktop layouts use the full available width, with reflector control and Favorites side by side on wider screens. Tables scroll inside their containers when necessary and retain the header. On smaller screens the layout stacks sections and preserves touch-friendly controls.

The **Compact / Comfortable** selector beside the language selector is stored in the current browser's local storage. It is independent of gateway configuration and never changes audio timing. If browser storage is unavailable, the current session still works; defaults apply next time.

## Favorite order

1. Select **Manual order** in Favorites. Clear any text search before moving entries.
2. Select **All groups** to reorder the full list, or select one group (including Ungrouped) to move entries only among that group's existing slots. Moving a favorite never changes its group.
3. Drag the handle onto another row on a desktop, or use the move-to-top, up, down and move-to-bottom buttons. The buttons also work with keyboard and touch navigation.
4. The server saves the order to the existing Web settings file. A successful persistence message confirms the write; if no settings file is configured, the order is in RAM only. A write failure is reported, rather than claiming durable storage.

The existing array order is retained on upgrade; there is no schema migration. New entries are appended. Editing a note or group retains that entry's position. JSON exports contain entries in the saved order. Import places file entries in file order first, then appends unmatched existing favorites in their previous order. Duplicate or invalid imports are rejected. The same target cannot appear twice.

The name, protocol, recent-link and most-linked views are presentation-only. Switching back to Manual restores the saved order. Recent link time uses the retained local history and available current-session events; Most linked counts retained successful link events, including read-only confirmations. With no history, equally ranked entries remain in manual order. No external services are queried.

If another browser changes the favorites before your save, the server rejects your stale update; refresh and retry. Reordering does not link or unlink a reflector. It is available while a configured managed gateway is stopped or running. A gateway transition temporarily disables editing. Existing token authentication and TX opt-in apply.
