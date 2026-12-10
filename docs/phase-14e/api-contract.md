# Phase 14E — API Contract

Base path: `/api/v1/integration/`. Authentication: JWT bearer (existing platform auth).
All error bodies use the platform envelope:

```json
{"error": {"code": 400, "message": "Validation failed", "details": {...}, "request_id": "..."}}
```

## Services

### `GET /services/`
Permission: `integration.view`. Query: `strategy` (slug, optional).

```json
[
  {
    "id": "uuid", "name": "ST Primary", "strategy": "st-daily-touch",
    "strategy_name": "ST Daily Touch (Reclaim/Breakout)",
    "execution_mode": "LIVE", "host_ref": "prod-ubuntu-1",
    "heartbeat_interval_seconds": 30, "adapter_version": "1.0.0",
    "is_enabled": true, "reported_state": "RUNNING",
    "trading_account_ref": "ZR-OWNER", "created_at": "...", "updated_at": "..."
  }
]
```

### `POST /services/` (integration.manage)
Body: `name`, `strategy` slug, optional `trading_account` UUID, `host_ref`,
`heartbeat_interval_seconds`, `adapter_version`. `execution_mode` is **not accepted** — it is
derived from the strategy policy. 201 with the service.

### `GET /services/{id}/`
404 when the service is outside the caller's scope.

### `GET /services/{id}/health/`

```json
{
  "service": "uuid",
  "derived_status": "UNKNOWN",
  "reason": "No heartbeat has been received; the service state is unknown.",
  "heartbeat": {"last_at": null, "age_seconds": null,
                 "expected_interval_seconds": 30, "sequence": null,
                 "adapter_version": null},
  "reported_state": "UNKNOWN",
  "snapshot": {"available": false, "captured_at": null,
               "sequence": null, "freshness": "UNKNOWN"},
  "warnings": ["NO_HEARTBEAT", "NO_SNAPSHOT"],
  "command_dispatch_enabled": false,
  "live_authorized_for_request_user": false
}
```

Warning codes: `NO_HEARTBEAT`, `NO_SNAPSHOT`, `SNAPSHOT_STALE`, `UNPROTECTED_POSITIONS`,
`RECONCILIATION_ISSUES`. Status values: DISABLED, UNKNOWN, RUNNING, STOPPED, DEGRADED, STALE,
DISCONNECTED.

### `GET /services/{id}/latest-snapshot/`

Either `{"available": false, "reason": "..."}` or:

```json
{
  "available": true, "snapshot_id": "uuid", "sequence": 42,
  "schema_version": "1.0", "captured_at": "...", "received_at": "...",
  "trading_date": "2026-12-09", "freshness": "LIVE",
  "positions": 3, "orders": 0, "accepted": true
}
```

`raw_payload`, hashes of broker payloads and diagnostics are never returned.

### `GET /services/{id}/events/?limit=50&offset=0&event_type=...`

```json
{"count": 4, "limit": 50, "offset": 0,
 "results": [{"id": "uuid", "event_type": "REGISTERED", "actor_email": "...",
              "occurred_at": "...", "result": "SUCCESS",
              "correlation_id": "", "error_summary": ""}]}
```

## Commands

### `GET /commands/?service=&state=&action=&limit=&offset=`
Own requests, or all for `integration.manage`. Same paginated envelope.

### `POST /commands/` (integration.manage)

```json
{"service": "uuid", "action": "HEALTH_CHECK", "idempotency_key": "optional",
 "ttl_seconds": 600, "reason": "optional"}
```

201 created, 200 when an idempotent match exists. 400 for invalid action/ttl/missing LIVE
authorization, 403 missing permission, 404 foreign service.

### `GET /commands/{id}/` — 404 for foreign commands.

### `POST /commands/{id}/approve/`
Body `{"reason": "optional"}`. 400 expired/invalid state, 403 self-approval or missing permission.
Response is the APPROVED command. **No dispatch.**

### `POST /commands/{id}/reject/`
Body `{"reason": "required"}`. 400 without a reason.

### `POST /commands/{id}/cancel/`
Requester or manager. PENDING/APPROVED only.

## Trading accounts

### `GET|POST /trading-accounts/`
View: own accounts. Create requires `integration.manage`.
Create body: `name`, `external_ref`, optional `broker`, `environment`, `strategies` (slugs).
Unknown fields (including passwords/secrets) are ignored and never stored. Duplicate
`(user, external_ref)` → 400.

## LIVE authorizations

### `GET /live-authorizations/?strategy=`
Own rows; approvers see all.

### `POST /live-authorizations/` (integration.view)
Body: `strategy` slug, `trading_account` UUID, optional `expires_at`, `reason`.
Creates PENDING. 400 for paper-only strategy, non-LIVE/inactive/unlinked account, or another
user's account.

### `POST /live-authorizations/{id}/grant/` (live.authorize)
Body optional `expires_at` (future, ≤30 days). Self-approval → 403 unless superuser. 200 ACTIVE.

### `POST /live-authorizations/{id}/revoke/` (live.authorize)
Body optional `reason`. 200 REVOKED. Revoked rows cannot be re-granted.

## Execution modes

### `GET /execution-modes/`
All policies: `strategy`, `mode`, `supports_live`, `execution_location`, `reason`, `updated_at`.

### `POST /execution-modes/{slug}/change/` (live.authorize)
Body `{"mode": "LIVE"|"PAPER", "reason": "..."}`. LIVE rejected for `index-avg` or any strategy
without `supports_live`. Audited.

## Status codes summary

| Code | Meaning |
|---|---|
| 200 | Success / idempotent replay |
| 201 | Created |
| 400 | Validation or lifecycle rule violation |
| 401/403 | Unauthenticated / missing permission |
| 404 | Not found or outside the caller's scope |
| 429 | Command throttle exceeded |
| 500 | Unhandled server error (safe message, request id) |

## Not exposed

Raw snapshot payloads, heartbeat diagnostics, filesystem paths, broker credentials, tokens,
command `result` blobs, arbitrary command arguments.
