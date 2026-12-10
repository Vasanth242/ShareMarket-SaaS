# Phase 14E — Notification Design

## 1. Existing foundation reused

- `NotificationEvent` (in-app record, user-scoped).
- `NotificationDelivery` (unique `dedupe_key`, attempts, status). This is the deduplication ledger.
- `notify_once()` added to `apps/notifications/services.py`: creates an event only when no `SENT`
  delivery exists for `channel:event_type:dedupe_key`; a failed delivery is retried.

In-app channel is `in_app`; delivery rows are written with `status=SENT`. The log channel still
runs through `notify()` for operational logging.

## 2. Events prepared

| Event type | Trigger | Severity | Recipient | Dedupe key |
|---|---|---|---|---|
| `integration.service.started` | STARTED lifecycle event | SUCCESS | service owner | lifecycle event id |
| `integration.service.stopped` | STOPPED lifecycle event | INFO | service owner | lifecycle event id |
| `integration.service.degraded` | DEGRADED lifecycle event | WARN | service owner | lifecycle event id |
| `integration.service.disconnected` | DISCONNECTED event / sync | ERROR | service owner | lifecycle event id |
| `integration.service.heartbeat_stale` | STALE derived by sync | WARN | service owner | lifecycle event id |
| `integration.service.recovered` | RECOVERED after stale/disconnect/stop | SUCCESS | service owner | lifecycle event id |
| `integration.snapshot.ingest_failed` | ingest command failure | ERROR | service owner | endpoint + SHA-256(error) |
| `integration.command.requested` | command created | INFO | service owner | command id |
| `integration.command.approved` | command approved | INFO | requester | command id |
| `integration.command.rejected` | command rejected | WARN | requester | command id |
| `integration.command.cancelled` | command cancelled | INFO | requester | command id |
| `integration.command.failed` | command expired | ERROR | requester | command id |
| `integration.live_authorization.granted` | grant | WARN | beneficiary | authorization id |
| `integration.live_authorization.revoked` | revoke | WARN | beneficiary | authorization id |
| `integration.execution_mode.changed` | policy change | WARN | actor | transition timestamp |

`integration.command.succeeded` is **not emitted** in this phase because no command is ever executed.

## 3. Deduplication and retry safety

- `notify_once` checks `NotificationDelivery.dedupe_key` before creating an event.
- Lifecycle transitions use the event primary key, so re-running `sync_service_health` with an
  unchanged state does not create a second event (state-transition check happens first).
- Ingest failures dedupe on the error digest, so a repeating identical validation error produces one
  notification until it changes.
- Command/authorization events use the record id, so a retried request cannot duplicate them.
- A delivery marked `FAILED` is retried on the next call; `SENT` is terminal for that key.

## 4. Payload hygiene

Notification metadata contains ids, action names and strategy slugs only. It never contains broker
payloads, tokens, filesystem paths, raw snapshots or command result blobs.

## 5. User targeting

- Service lifecycle and command-request events: service owner.
- Command decision/failure: requesting user.
- LIVE authorization: beneficiary.
- Execution-mode change: the actor.

## 6. Telegram status — not implemented

- No Telegram bot token, chat id, connector or HTTP client exists in the repository.
- No real Telegram message was sent during development or testing.
- To enable it later: add a `TelegramNotificationChannel` implementing
  `NotificationChannel.send`, register it as a configured default channel, store the bot token in
  environment/secret storage, and create `NotificationDelivery` rows for `channel="telegram"` with
  the same dedupe key strategy. Per-user chat ids would need a user preference model.
- Until then, notifications are in-app records only (and logged).

## 7. Auditability

Each notification-producing operation also writes an `AuditRecord` (`integration.*` events), so
operator actions remain traceable even if notification delivery is unavailable.
