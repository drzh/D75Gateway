[简体中文](tasks.md) | **English**

# Background task feedback

The authenticated `POST /api/command` and `POST /api/lifecycle` APIs return a unique `task_id` for accepted operations. The original HTTP 202 acceptance is not a successful command execution. The `tasks` array and `task_epoch` in `GET /api/status` provide correlated feedback. A managed application retains task outcomes across radio-worker stop/start; process restart clears the registry. The most recent 128 records are bounded in memory, evicting terminal entries before pending ones.

| State | Meaning |
|---|---|
| `queued` | Accepted, waiting until radio/session activity permits execution. |
| `running` | Application has begun, but its required outcome is not yet confirmed. |
| `completed` | Operation-specific completion criterion met. |
| `failed` | The operation was refused or produced an error; see the detail. |
| `cancelled` | Superseded, interrupted or stopped before completion. |
| `timeout` | Queue or acknowledgement deadline elapsed. |

A link completes on matching `rw` or `ro` protocol state, never simply on saving desired intent. DPlus authentication confirms server login, not a separate module ACK. Unlink completes when the local connection and reconnect intent are cleared; a UDP peer receipt is not guaranteed. A link awaiting confirmation times out after 60 seconds; the normal connection recovery process can continue independently. A command queued behind busy audio expires after 30 seconds without executing. Preview and Info complete only after their local voice packets have been sent; a local interruption cancels playback. This cannot prove that the radio loudspeaker was audible. Host refresh or edit completes after the new catalog is applied; a stop during background disk writes may leave saved data for the next launch. Gateway Start means the worker is active, not that the radio or reflector is connected. Stop means the worker has released its resources.

The dashboard polls status every two seconds and shows separate task rows; completion does not overwrite a newer command. Successful tasks disappear from the notification panel five seconds after display. Failure, cancellation and timeout can be dismissed; underlying details remain in bounded task history. A lost connection, service restart or evicted record is not treated as success. The desktop launcher uses the same task registry for its Start/Stop feedback.

In v0.8.8 the task summary reserves one row and opens a floating scrollable overlay. Issues count failed/cancelled/timeout; individual outcomes remain available and successful entries expire as before. Opening, closing or updating tasks does not shift Overview controls.
