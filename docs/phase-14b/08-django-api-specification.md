# 08 — Django REST API Specification

All endpoints are **read-only** in this phase. No command endpoints exist. All require
authentication; all are tenant/ownership scoped; all use DRF pagination (`?limit=&cursor=`).

Common conventions:
- Base: `/api/v1/integration/`
- Errors: existing envelope `{"error": {"code", "message", "details", "request_id"}}`
- Timestamps: ISO-8601 UTC in responses; frontend renders IST.
- Financial values: strings (Decimal), never floats.
- `404` for foreign objects (no existence leak); `403` only for known-but-forbidden actions.
- ETag/`If-None-Match` supported on snapshot reads.

## 1. Integration health
`GET /api/v1/integration/health/` — auth: any authenticated user with `trades.view`.
Response: `{endpoint, state, last_snapshot_at_utc, age_seconds, freshness, schema_version}`.
Errors: 401, 403.

## 2. Integration heartbeat
`GET /api/v1/integration/heartbeat/` — permission `trades.view`.
Response list: `[{sequence, captured_at_utc, received_at_utc, health}]`, paginated.

## 3. Latest ST snapshot
`GET /api/v1/integration/snapshots/latest/` — permission `trades.view`.
Response: metadata + normalized payload (redacted) + `stale` bool + `degraded` flags.
`404` if none ever ingested. Never returns raw token fields (none are stored).

## 4. Snapshot history
`GET /api/v1/integration/snapshots/?from=&to=&limit=` — permission `trades.view`.
Returns metadata only (no payload) by default; `?include_payload=true` requires
`admin.audit.view`.

## 5. Positions
`GET /api/v1/positions/?status=&strategy=&freshness=&symbol=` — permission `trades.view`.
Response item: symbol, strategy_slug, mode, side, entry, current_price (nullable),
original/filled/remaining qty, target1/2, strategy_sl, broker_verified_sl, sl_order_id,
t1_status, t2_status, position_status, protection_state, reconciliation_status,
last_update_utc, freshness.

## 6. Position detail
`GET /api/v1/positions/<uuid>/` — includes ledger timeline, order list, fills, SL history,
target history, reconciliation timeline, risk events, audit references.

## 7. Orders
`GET /api/v1/live-orders/?position=&status=&from=&to=` — permission `trades.view`.
Includes `uncertain` flag and `source`.

## 8. Fills
`GET /api/v1/live-fills/?order=&from=&to=`.

## 9. Execution events
`GET /api/v1/execution-events/?position=&type=&from=&to=` — read-only ledger view.

## 10. Reconciliation
`GET /api/v1/reconciliation/runs/` and `GET /api/v1/reconciliation/issues/?status=&severity=`.
`GET /api/v1/reconciliation/summary/` → counts by status.

## 11. Risk events
`GET /api/v1/risk-events/?severity=&open=true`.

## 12. Service health
`GET /api/v1/services/health/` — st, adapter, django, postgres, redis, worker, broker.
Existing `/health/`, `/health/live/`, `/health/ready/` remain for infrastructure probes.

## 13. Audit
`GET /api/v1/audit/` — existing admin endpoint, permission `admin.audit.view`; add filters for
integration events.

## 14. Permissions

| Permission | Grants |
|---|---|
| `trades.view` (existing) | Read positions/orders/fills/events/reconciliation |
| `integration.view` (new) | Read integration health/snapshots |
| `integration.admin` (new) | Read snapshot payloads, manage endpoints |
| `admin.audit.view` (existing) | Audit |

## 15. Validation and idempotency

- GETs are naturally idempotent; cache headers + ETag.
- No POST/PUT/PATCH/DELETE endpoints in 14B/14E.
- Any future command endpoint requires a separate approval and idempotency key.

## 16. Pagination and limits

Default 50, max 200. Snapshot payload reads capped at 1 MB. Date range max 31 days per request.
