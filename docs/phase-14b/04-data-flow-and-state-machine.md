# 04 — Data Flow and State Machine

## 1. End-to-end flow

```
ST process (authoritative)
  → writes runtime state files (unchanged)
  → adapter reads allowlisted files
  → adapter validates + normalizes + hashes
  → atomic snapshot publish (sequence N)
  → Django ingest: schema/hash/sequence/timestamp checks
  → ledger append + position/order/protection upsert
  → reconciliation evaluation
  → risk/protection status computation
  → read APIs
  → React dashboard (polling; explicit freshness labels)
```

## 2. Ingest contract

1. **Authenticate** (mTLS/HMAC or local trusted mount).
2. **Verify** schema version, `snapshot_sha256`, required fields, types, and Decimal parse.
3. **Ordering:** accept only `sequence > last_accepted_sequence`; identical sequence + hash is a
   no-op (idempotent); identical sequence with a different hash is rejected as tampering.
4. **Freshness:** compute `age = now_utc − captured_at_utc`; beyond threshold → mark STALE.
5. **Transaction:** write snapshot, ledger events, and derived rows in one transaction.
6. **Derive:** positions, missing/unexpected, protection status, reconciliation issues.
7. **Audit:** ingest success/rejection with reason; never store the raw token-bearing fields.

## 3. Degradation rules (never invent data)

| Condition | Result |
|---|---|
| ST service inactive | `ST_DOWN`; positions `STALE`; no quantity change |
| Snapshot stale (> 3 intervals) | `STALE_DATA`; dashboard shows last capture time |
| Snapshot incomplete | Only provided fields updated; missing remain `null` + issue |
| Malformed position | Reject position, create `MANUAL_REVIEW_REQUIRED`; keep last known |
| Missing broker order ID | Protection `UNKNOWN`; never assume protected |
| Broker vs local conflict | Reconciliation `MISMATCH`; broker wins for display of fills |
| Partial exit pending | Position `PENDING`; remaining = confirmed filled subtraction only |
| SL unverifiable | `UNPROTECTED`; alert |
| Adapter disconnected | `INTEGRATION_DOWN`; no new ingest |
| Django/Redis restart | Re-read latest snapshot; Redis rebuildable; no data loss |

## 4. Position state machine (read-only projection)

```
OBSERVED_ENTRY → OPEN_PROTECTED ⇄ OPEN_UNPROTECTED
        │                 │
        │                 ├── T1_REACHED → T1_PARTIAL → T1_COMPLETE
        │                 │                    └── REMAINING_RECALCULATED
        │                 ├── T2_REACHED → EXIT_SUBMITTED → EXIT_FILLED → CLOSED
        │                 └── EXIT_SUBMITTED → EXIT_UNCERTAIN → MANUAL_REVIEW
        └── ENTRY_UNCERTAIN → MANUAL_REVIEW
```

Rules:
- Only broker-confirmed fills advance quantity states.
- `T1_COMPLETE` is one-way; a repeated T1 event is ignored (idempotent key).
- `EXIT_UNCERTAIN` blocks automatic retries and requires reconciliation.
- A position never returns to `OPEN_*` after `CLOSED` except via a new, new-ID position.

## 5. Protection state machine

```
UNKNOWN → VERIFIED_PROTECTED
        → UNPROTECTED (missing/mismatch/terminal SL)
UNPROTECTED → VERIFIED_PROTECTED (only after new broker verification)
```
Strategy SL and broker-verified SL are separate fields; the dashboard never conflates them.

## 6. Order lifecycle projection

`REQUESTED → ACKNOWLEDGED → (PARTIALLY_FILLED →) FILLED | REJECTED | CANCELLED | UNCERTAIN`

`UNCERTAIN` is a first-class state: the platform stores it and requires reconciliation; it never
resubmits automatically.

## 7. Correlation

Every snapshot carries `snapshot_id`; derived events carry `correlation_id = snapshot_id` and a
`source_system` of `st_adapter`. Ledger idempotency key derives from
`(strategy, account, symbol, event_type, broker_order_id|snapshot_sequence, quantity, price)`.

## 8. Freshness semantics for the UI

| Label | Meaning |
|---|---|
| LIVE | Snapshot age < 1 interval and ST active |
| DELAYED | 1–3 intervals |
| STALE | > 3 intervals or ST down |
| UNKNOWN | No snapshot ever received |
