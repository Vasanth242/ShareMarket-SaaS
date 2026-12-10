# Phase 14E — Command Lifecycle

## 1. Allowlisted registry

| Action | LIVE authorization required | Notes |
|---|---|---|
| `START` | yes (when service mode = LIVE) | Requires service trading account |
| `STOP` | no | Risk-reducing operation |
| `RESTART` | yes (when service mode = LIVE) | |
| `HEALTH_CHECK` | no | Read-only intent |

There is no free-form command, argument list, shell string or script path. Unknown actions are
rejected at serializer and service level.

## 2. States and transitions

```
PENDING ──approve──► APPROVED ──dispatch*──► DISPATCHED ──ack*──► ACKNOWLEDGED
   │                    │                         │                    │
   │                    │                         └──fail*──► FAILED    └──run*──► RUNNING
   ├──reject──► REJECTED├──cancel──► CANCELLED                                   │
   └──expire──► EXPIRED └──expire──► EXPIRED                        ┌────────────┴──────────┐
                                                                   succeeded*            failed*
```

`*` transitions exist in the state machine for a future transport but **no API or service performs
them in Phase 14E**. `dispatch_command()` raises `CommandExecutionDisabled`.

## 3. Creation guards (in order)

1. `integration.manage` permission.
2. Service enabled.
3. Action in allowlist.
4. `ttl_seconds` between 60 and 3600.
5. Idempotency lookup `(service, action, idempotency_key)` → returns the existing command
   (`created=False`, HTTP 200).
6. LIVE START/RESTART: a usable LIVE authorization must exist for the **service owner** and the
   linked trading account.
7. Row created as PENDING with a unique correlation id and expiry.
8. Lifecycle event `COMMAND_REQUESTED`, audit record, deduplicated notification.

Creating a command never contacts the service.

## 4. Approval guards

1. `integration.manage`.
2. State must be PENDING.
3. Not expired — otherwise the row is persisted as EXPIRED and the call returns 400.
4. Approver must differ from requester unless superuser.
5. LIVE START/RESTART re-checks the authorization.
6. Transition PENDING → APPROVED inside a transaction with `select_for_update`.
7. Lifecycle event `COMMAND_APPROVED`, audit, notification.

Approval records intent only. No dispatch occurs.

## 5. Rejection / cancellation / expiry

- Reject: PENDING only, reason required, terminal.
- Cancel: requester or manager; PENDING/APPROVED only; terminal.
- Expiry: `expire_service_commands` marks PENDING/APPROVED past `expires_at` as EXPIRED, writes a
  failed lifecycle event and a deduplicated failure notification. Approval checks expiry again.

## 6. Idempotency and replay protection

- Optional client `idempotency_key` (≤64 chars); unique per service+action.
- Every command has a unique `correlation_id` (UUID4 hex).
- Expiry prevents stale requests from being approved later.
- No endpoint can set a state directly; state only changes through guarded service calls.
- Unknown or cross-user command ids return 404.

## 7. Error semantics

| Condition | Service exception | HTTP |
|---|---|---|
| Missing permission | `CommandForbidden` | 403 |
| Invalid action/ttl/state/expiry/authorization | `CommandError` | 400 |
| Foreign service/command | queryset miss | 404 |
| Attempted dispatch | `CommandExecutionDisabled` | never exposed |

Error bodies use the platform envelope `{"error": {"code", "message", "details", "request_id"}}`
and never include service paths, payloads or credentials.

## 8. Future transport (not implemented)

See `architecture.md` §7. Before any execution is enabled a separate approval must define:
transport, dispatcher identity, HMAC/mTLS keys, acknowledgement protocol, failure recovery and
rollback. The current phase deliberately has no code path that can start, stop or restart anything.
