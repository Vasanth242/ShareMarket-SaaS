# 07 — Reconciliation Engine

## 1. Purpose and limits

Detect divergence between ST-reported state, ShareMarket's stored projection, and (future) broker
truth. It is **read-only**: it records issues and raises alerts; it never repairs, cancels, replaces,
or submits anything.

## 2. Inputs

1. `IntegrationSnapshot` (ST-reported, newest accepted).
2. ShareMarket `LivePosition`/`LiveOrder`/`StopLossProtection` projection.
3. Broker positions (future 14C read-only adapter).
4. Broker order history and trade/fill history (future).
5. Local ST lock/duplicate summaries from the snapshot.

## 3. Statuses

| Status | Meaning |
|---|---|
| `MATCHED` | All compared fields agree within tolerance |
| `MISMATCH` | Confirmed disagreement in quantity/price/order |
| `PENDING` | An exit/entry is submitted but not confirmed |
| `STALE` | Input older than threshold |
| `UNKNOWN` | Required input unavailable |
| `UNPROTECTED` | Position exists without verified broker SL |
| `MANUAL_REVIEW_REQUIRED` | Ambiguity that automation must not resolve |

Tolerances: quantity exact; price within 1 tick; average price within `max(1 tick, 0.05%)`.

## 4. Checks

| Check | Detection | Status |
|---|---|---|
| Missing position | Broker/ST has symbol; projection does not | `MISMATCH` |
| Unexpected position | Projection has symbol; broker does not | `MISMATCH` |
| Quantity mismatch | Any of entry/remaining differ | `MISMATCH` |
| Average price mismatch | Beyond tolerance | `MISMATCH` |
| Duplicate order | Two live orders same symbol/side/intent | `MANUAL_REVIEW_REQUIRED` |
| Missing order | Fill exists without order record | `MANUAL_REVIEW_REQUIRED` |
| Partial fill mismatch | Filled qty ≠ sum(fills) | `MISMATCH` |
| SL missing | No active broker SL | `UNPROTECTED` |
| SL quantity mismatch | SL qty ≠ remaining qty | `UNPROTECTED` |
| SL price mismatch | Trigger beyond tolerance vs strategy SL | `MISMATCH` |
| SL cancellation uncertain | Cancel requested, no confirmation | `MANUAL_REVIEW_REQUIRED` |
| T1 mismatch | T1 flag/fill inconsistent | `MANUAL_REVIEW_REQUIRED` |
| Remaining qty mismatch | Remaining ≠ original − confirmed exits | `MISMATCH` |
| Closed with active SL | Position closed; SL still live | `MANUAL_REVIEW_REQUIRED` |
| Stale snapshot | Age > 3 intervals | `STALE` |
| Unknown ownership | Broker position not attributable to ST | `UNKNOWN` |

## 5. Ownership attribution

A broker position is ST-owned only if at least one holds:

- its `broker_order_id`/`broker_sl_order_id` matches an ST-reported order, or
- its symbol appears in ST `tool_positions_today.json` with matching entry quantity/time, or
- its tag/`tag` field matches the ST tag convention, where available.

Otherwise it is `UNKNOWN` and must not be adopted, displayed as ST P&L, or acted upon. Manual
positions are never merged into strategy P&L.

## 6. Runs

```
ReconciliationRun
  id, trigger (scheduled|manual|ingest), started_at_utc, finished_at_utc,
  snapshot_id, status (OK|ISSUES|ERROR), counts{matched,mismatch,pending,stale,unknown,unprotected,manual}
ReconciliationIssue
  id, run fk, position_id nullable, symbol, code, severity, expected jsonb,
  observed jsonb, status (OPEN|ACKNOWLEDGED|RESOLVED), detected_at_utc, resolved_at_utc
```

Issues are append/update-status only; they are never deleted. A repeated identical issue on the same
run updates the last-seen time rather than creating duplicates.

## 7. Scheduling

- Trigger on ingest (cheap checks) and on a 30–60 s schedule (future Celery).
- Single-flight per account via advisory lock/`SELECT ... FOR UPDATE SKIP LOCKED`.
- On Redis/worker outage, ingest-time checks still run; scheduled runs are marked delayed.

## 8. Safety

- No broker mutation, no state repair, no retry of uncertain orders.
- A reconciliation issue never changes strategy SL or position quantity.
- Resolution requires either new broker-confirmed evidence or explicit human acknowledgement.

## 9. Testing

Fixtures for each check; explicit tests that (a) T1 partial leaves remaining = original − confirmed,
(b) missing remaining quantity yields `MANUAL_REVIEW_REQUIRED` and never restores original qty,
(c) cancellation without confirmation is never treated as removed, (d) unknown ownership is not
adopted.
