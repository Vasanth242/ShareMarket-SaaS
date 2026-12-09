# ST Integration Adapter — Snapshot Schema v1.0

Read-only contract between the standalone ST process and ShareMarket.
Schema version is pinned; `apps.integration.services` rejects any other version.

## Envelope

| Field | Type | Required | Notes |
|---|---|---|---|
| `schema_version` | string | yes | Must be `"1.0"` |
| `snapshot_id` | uuid string | yes | Unique per snapshot; reused id with different body is rejected |
| `sequence` | integer | yes | Monotonic, non-negative; must be greater than the last accepted |
| `captured_at_utc` | ISO-8601 | yes | UTC; >5 min in the future is rejected |
| `trading_date` | ISO date | no | IST session date from ST state |
| `source_system` | string | yes | `st_dailytouchzerodha` |
| `source_instance` | string | yes | Adapter identity, e.g. `st-primary` |
| `strategy_id` | string | yes | Must be `st-daily-touch` |
| `execution_mode` | string | yes | Must be `LIVE`; anything else is rejected by the bridge |
| `service_status` | object | yes | `state_present`, `observed_service_hint` |
| `positions` | array | yes | May be empty |
| `orders` | array | yes | Always empty (ST persists no order ledger) |
| `events` | array | yes | Always empty |
| `sources` | object | yes | Per-file `sha256`/`size`/`mtime`/`error`, plus duplicate-guard symbols |
| `degraded` | array | yes | One entry per unreadable/missing source |
| `provenance` | object | yes | Declares which fields are strategy-reported vs broker-verified |

## Position object

| Field | Type | Notes |
|---|---|---|
| `symbol` | string | ST trading symbol |
| `side` | string | `LONG` / `SHORT` |
| `original_qty` | decimal string or null | ST `qty` |
| `filled_entry_qty` | null | **ST does not persist this**; never inferred |
| `remaining_qty` | decimal string or null | ST `remaining_qty`; null if absent |
| `avg_entry_price` | decimal string or null | ST `entry` |
| `strategy_sl` | decimal string or null | ST `current_sl`, else `initial_sl` |
| `broker_verified_sl` | null | **Never populated by the adapter** |
| `target1` / `target2` | decimal string or null | ST targets |
| `t1_status` | `DONE` / `PENDING` | From ST `partial_done` |
| `t2_status` | string | Empty: ST does not persist a T2 flag |
| `protection_state` | `UNKNOWN` / `UNPROTECTED` | See below |
| `position_status` | `OPEN` / `CLOSED` / `UNKNOWN` | Derived from `remaining_qty` only |
| `broker_order_id` | string | ST `broker_order_id` if present |
| `broker_sl_order_id` | string | ST `broker_sl_order_id` if present |
| `provenance` | string | Always `strategy_reported` |
| `entry_time` | string | ST `entry_time` |

## Non-negotiable semantics

1. **`broker_verified_sl` is always null.** Only a future broker-read path may set it.
2. **`protection_state` is `UNKNOWN` when an SL order id exists** (existence ≠ verified
   protection) and `UNPROTECTED` when it does not. Never `PROTECTED`.
3. **`filled_entry_qty` is always null** — ST does not persist confirmed entry fills.
4. **Missing values are null**, never `0`.
5. **`position_status` is derived only from `remaining_qty`**; absent quantity → `UNKNOWN`.
6. **`orders`/`events` are empty** — ST has no order-ledger file. Reporting stale or invented
   orders would be worse than reporting none.

## Platform ingest mapping

`ingest_snapshot` persists `IntegrationSnapshot` (immutable, hash-addressed),
`IntegrationHeartbeat`, and upserts `ExternalPosition` rows keyed by `(endpoint, symbol,
position_status)`. Duplicate `(snapshot_id)` or `(sequence)` with the same hash is a no-op;
a different body is rejected.
