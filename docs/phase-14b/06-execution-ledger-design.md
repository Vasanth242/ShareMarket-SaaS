# 06 — Execution Ledger Design

## 1. Purpose

A durable, append-only record of what the strategy and broker actually did, so ShareMarket can
prove state transitions rather than trusting a mutable JSON file. It is written only by Django
ingest/reconciliation; never by the adapter directly.

## 2. Event schema

```
ExecutionLedger
  id                 uuid pk
  event_key          text unique          # idempotency
  event_type         text                 # enumerated below
  strategy_slug      text
  account_id         uuid  fk TradingAccount
  instance_id        uuid  fk StrategyInstance (nullable for legacy)
  position_id        uuid  fk LivePosition (nullable pre-entry)
  broker_order_id    text  nullable
  source_system      text                 # st_adapter | broker | sharemarket
  source_authority   text                 # strategy_reported | broker_confirmed
  event_at_utc       timestamptz
  recorded_at_utc    timestamptz default now()
  trading_date       date                 # IST
  previous_state     jsonb nullable
  new_state          jsonb nullable
  quantity           numeric(20,4) nullable
  price              numeric(20,4) nullable
  reason             text
  correlation_id     text                 # snapshot_id or reconciliation run id
  payload_sha256     text
  metadata           jsonb
```

Indexes: `(strategy_slug, event_at_utc)`, `(account_id, event_at_utc)`, `(position_id, event_at_utc)`,
`(event_type, event_at_utc)`, `(broker_order_id)`.

## 3. Event types

`SIGNAL_GENERATED`, `ENTRY_REQUESTED`, `ENTRY_ACKNOWLEDGED`, `ENTRY_REJECTED`,
`ENTRY_PARTIALLY_FILLED`, `ENTRY_FILLED`, `SL_REQUESTED`, `SL_ACKNOWLEDGED`, `SL_MODIFIED`,
`SL_CANCELLED`, `SL_VERIFIED`, `SL_VERIFICATION_FAILED`, `T1_REACHED`, `T1_EXIT_SUBMITTED`,
`T1_PARTIALLY_FILLED`, `T1_FILLED`, `REMAINING_QTY_RECALCULATED`, `SL_MOVED_TO_COST`, `T2_REACHED`,
`FULL_EXIT_SUBMITTED`, `EXIT_FILLED`, `EXIT_REJECTED`, `EXIT_UNCERTAIN`,
`RECONCILIATION_STARTED`, `RECONCILIATION_COMPLETED`, `MANUAL_INTERVENTION_REQUIRED`.

## 4. Idempotency

`event_key = sha256(canonical_json({
  strategy_slug, account_id, symbol, event_type,
  broker_order_id or f"seq:{snapshot_sequence}",
  quantity, price, event_at_utc_bucket
}))`

- Unique constraint on `event_key`; duplicate insert is caught and ignored (returns existing).
- Handling is inside `transaction.atomic` with `ON CONFLICT DO NOTHING` semantics or
  `get_or_create` under the unique key.
- Quantity/price are part of the key specifically so that a genuine second fill at a different price
  is not deduplicated away.
- Snapshot-derived events use the snapshot sequence, so re-ingesting the same snapshot is a no-op.

## 5. Duplicate-event prevention beyond the key

1. Snapshots are sequence-monotonic; equal sequence + equal hash is a no-op; equal sequence +
   different hash is rejected.
2. Position-level guards: `TARGET_EXECUTION` has a unique `(position, target)` so T1/T2 cannot be
   recorded twice.
3. State guards: a `CLOSED` position rejects new fill events unless a new position id is created.
4. Reconciliation never emits fills; only broker-confirmed data creates fill events.

## 6. The critical transaction gap

**Scenario:** broker accepts the order; the process crashes before persisting the acknowledgement.

ShareMarket's behavior (read-only, correct):

1. On ingest, a position/order may appear with `broker_order_id` known but no matching ledger
   `ENTRY_ACKNOWLEDGED`.
2. Reconciliation runs and looks for the broker order by ID (or by symbol/quantity/time when the ID
   is missing) using **read-only** broker history (future 14C+).
3. If the broker shows the order/fill → emit `*_ACKNOWLEDGED`/`FILLED` with
   `source_authority=broker_confirmed` and reconcile the ledger.
4. If the broker has no such order → mark `ENTRY_UNCERTAIN`, create a `MANUAL_REVIEW_REQUIRED`
   issue, and alert.
5. **Never resubmit.** The ledger has no `resubmit` event type, and no command endpoint exists.

The same rule applies to exits and SL operations.

## 7. Invariants enforced by services/tests

- No UPDATE/DELETE API for ledger rows.
- `SL_MOVED_TO_COST` requires prior `T1_FILLED` and a `REMAINING_QTY_RECALCULATED`.
- `T1_FILLED.quantity ≤ position.original_qty − already-filled exits`.
- `FULL_EXIT` quantity equals confirmed remaining quantity at time of submission.
- `SL_VERIFIED` requires a broker evidence payload; strategy-reported SL alone cannot verify.
- Every event has `source_system` and `source_authority`.

## 8. Why not rely on ST JSON

ST JSON is a snapshot of operational state, may be mid-write, and can be stale or partial. The
ledger provides ordered, deduplicated, attributable history that survives ST file loss and gives the
dashboard an audit trail.
