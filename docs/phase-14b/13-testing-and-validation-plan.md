# 13 — Testing and Validation Plan

No test in this plan was executed in 14B; this defines future coverage and acceptance.

## 1. Test layers

| Layer | Tooling | Scope |
|---|---|---|
| Unit | pytest/`manage.py test` | Parsers, Decimal math, state machines, key derivation |
| API | DRF `APIClient` | Auth, RBAC, ownership, schemas, pagination, errors |
| Adapter | pytest | File handling, atomic writes, redaction, corrupt input |
| Snapshot schema | jsonschema | Version pin, required/optional fields, type coercion rejection |
| Security | custom | Tenant isolation, token file inaccessible, no secrets in payload |
| Recon | fixtures | Every status and issue code |
| Failure | fault injection | Missing/duplicate/stale/truncated snapshots |
| Load | locust/k6 | Read endpoints, ingest rate |
| Deployment | staged Linux | Reboot, restore, rollback |

## 2. Mandatory scenarios

### Target 1 (quantity correctness)
- Original 100, T1 requested 50, confirmed fill 50.
- Remaining must be 50 (from confirmed fill), not 50 assumed before confirmation.
- `SL_MOVED_TO_COST` applies to 50 only; SL quantity evidence must equal 50.
- If verification fails → `UNPROTECTED`, alert, no auto-fix.

### Partial exit
- Requested 50, confirmed 20 → remaining decreases by 20 only.
- Ledger records `EXIT_PARTIALLY_FILLED` qty 20; requested-vs-filled stored separately.
- Dashboard shows requested and confirmed distinctly.

### Ambiguous exit
- Exit submitted, acknowledgement lost.
- No duplicate exit event; order `UNCERTAIN`; reconciliation issue;
  `MANUAL_REVIEW_REQUIRED`.
- Test asserts no second submission path exists.

### SL cancellation
- Cancel requested, broker confirmation absent.
- `CANCEL_UNCERTAIN`; replacement SL not marked verified; position `UNPROTECTED`.

### Restart recovery
- Partial exit occurred; snapshot lacks `remaining_qty`.
- System must raise `MANUAL_REVIEW_REQUIRED` and must **not** restore original quantity.

## 3. Additional required cases

- Missing `broker_order_id` → `UNKNOWN`, never protected.
- Duplicate snapshot (same seq/hash) → no-op; same seq/different hash → rejected.
- Out-of-order/older sequence → ignored with audit.
- Broker position not attributable → `UNKNOWN`, not adopted.
- Closed position with active SL → `MANUAL_REVIEW_REQUIRED`.
- Day rollover with unresolved positions → warning, positions carried.
- PostgreSQL unavailable → 503, no partial write.
- Two concurrent ingests → one wins, other no-op.
- Index-avg isolation: no live adapter path, no credentials.
- Secret scan: assertions that responses/logs contain no token patterns.

## 4. Acceptance criteria

- 100% of mandatory scenarios pass with explicit assertions on quantities/statuses.
- No test relies on real broker calls; all broker data mocked/recorded.
- Property tests: malformed JSON never raises unhandled exceptions in adapter/ingest.
- Load: read endpoints p95 < 300 ms at 50 rps on staging (future measurement).
- Deployment: clean install, reboot recovery, backup/restore verified.

## 5. Explicitly unvalidated

Everything above is planned. No broker reconciliation, parity, or deployment evidence exists in 14B.
