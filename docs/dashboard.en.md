[简体中文](dashboard.md) | **English**

# Dashboard density and favorite ordering

## Layout

Compact is the default density in all six pages. Desktop layouts use the full available width, with reflector control and Favorites side by side on wider screens. Tables scroll inside their containers when necessary and retain the header. On smaller screens the layout stacks sections and preserves touch-friendly controls.

The **Compact / Comfortable** selector beside the two always-visible language buttons is stored in the current browser's local storage. It is independent of gateway configuration and never changes audio timing. If browser storage is unavailable, the current session still works; defaults apply next time.

## Favorite order

1. Select **Manual order** in Favorites. Clear any text search before moving entries.
2. Select **All groups** to reorder the full list, or select one group (including Ungrouped) to move entries only among that group's existing slots. Moving a favorite never changes its group.
3. Drag the handle onto another row on a desktop, or use the move-to-top, up, down and move-to-bottom buttons. The buttons also work with keyboard and touch navigation.
4. The server saves the order to the existing Web settings file. A successful persistence message confirms the write; if no settings file is configured, the order is in RAM only. A write failure is reported, rather than claiming durable storage.

The existing array order is retained on upgrade; there is no schema migration. New entries are appended. Editing a note or group retains that entry's position. JSON exports contain entries in the saved order. Import places file entries in file order first, then appends unmatched existing favorites in their previous order. Duplicate or invalid imports are rejected. The same target cannot appear twice.

The name, protocol, recent-link and most-linked views are presentation-only. Switching back to Manual restores the saved order. Recent link time uses the retained local history and available current-session events; Most linked counts retained successful link events, including read-only confirmations. With no history, equally ranked entries remain in manual order. No external services are queried.

If another browser changes the favorites before your save, the server rejects your stale update; refresh and retry. Reordering does not link or unlink a reflector. It is available while a configured managed gateway is stopped or running. A gateway transition temporarily disables editing. Existing token authentication and TX opt-in apply.


## Editable reflector picker

The Link target, Add Favorite target and Startup reflector field share an editable combo box. Type a full target such as `XLX002C`, a prefix such as `XLX`, or a numeric substring such as `002`. The popup filters current Hosts as you type and preserves the entered value when there is no match or the catalog is temporarily unavailable. Use the arrow button to open or close the popup. Clear the input to browse all entries, starting with saved favorites and recently linked targets.

- Select a module A–Z using the module selector. A full typed target selects its exact module. Favorite and recent shortcuts keep their own module. The default module is A until another module is entered or selected.
- Use Up/Down and Enter to choose a suggestion, Escape to close, or click/tap a row. Enter only selects a suggestion; it never connects. Click Link to connect, Add to save a favorite, or Save configuration to save the startup reflector.
- Hosts results are paged (80 base names per page). The count describes catalog matches, not online modules. Up to 12 matching favorites and 12 recent links are included on the first page; exact duplicate targets are suppressed. Use the page buttons or type more characters to narrow the results.
- Matching uses the current effective host catalog including local overrides. An open popup refreshes when the catalog changes, with a short input debounce and stale-response protection. An unlisted full target may still be typed; the existing link validation and resolution policy applies.
- No list entry implies live availability, module availability or permission to transmit. Actual link confirmation remains in the task panel.

## Interface language

Click **简体中文** or **English** in the header. The selected button is highlighted and has `aria-pressed=true`. Labels and controls update immediately, including the setup wizard and task status labels; original free-form errors and logs remain as emitted. Before login the browser can stage a choice; authentication is required to save it on the gateway. The managed preference is independent of favorites, callsign and voice packs, and survives a restart. A failed write is reported and the confirmed preference is restored.

## Now Talking (v0.8.7)

Overview displays the accepted network D-STAR header: MYCALL, MY2, YOUR, RPT1/RPT2, reflector and protocol, start time, elapsed time and voice-frame count (accepted RX frames excluding gap-fill, successfully submitted TX frames). The existing polling interval is about two seconds; short transmissions may only appear in Last Heard/history. The current card clears after RX playback drains, timeout, loss/unlink or worker stop, and reports unavailable after a status request fails. TX shows the local callsign; CQ is not a confirmed private QSO. Local Echo/announcements are not network transmissions. Last Heard is separate recent RX metadata and can include the current speaker. The card is independent of persistent history and makes no external callsign lookup.

## Stable layout (v0.8.8)

A single persistent task toolbar reports queued, running, completed and issue counts; open a separately scrollable overlay, close with Escape/outside click/Close. Full long errors and routing are accessible through Details. Live station identity, destination, start time, duration, frame count, routing and recent RX keep their slots when idle, stale or disconnected. State changes update content rather than repositioning unrelated panels. User changes to language, density, window size or lists can still reflow the page.
