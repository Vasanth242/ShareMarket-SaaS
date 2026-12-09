# 15 — Open Risks and Decisions

## 1. Critical risks

| # | Risk | Impact | Mitigation | Status |
|---|---|---|---|---|
| R1 | ST and ShareMarket both try to execute | Duplicate live orders | ST remains sole executor; no command path; cutover only in 14L | Mitigated by design |
| R2 | Platform ST engine is paper-only; nobody has proven live parity | False "production ready" claim | 14D parity + 14J shadow; stop if divergent | Open |
| R3 | `order_manager.py` import side effects | Broker login during web startup | Process boundary; no imports; lint test | Mitigated by design |
| R4 | Stale/partial JSON looks authoritative | Wrong dashboard, wrong decisions | Freshness labels, hash, no-zero rule, STALE/UNKNOWN | Mitigated by design |
| R5 | Missing `filled_quantity` treated as requested | Overstated fills, wrong SL qty | Broker-confirmed fills only; nullable quantity; tests | Open (needs 14C/14D) |
| R6 | SL cancellation unconfirmed | Position believed protected when not | `CANCEL_UNCERTAIN` + UNPROTECTED; no auto-replace | Mitigated by design |
| R7 | T1 executed twice | Oversell / short position | Unique `(position, target)`; idempotent keys; state guard | Mitigated by design |
| R8 | Ambiguous broker ack | Duplicate order on retry | UNCERTAIN state; no resubmit event; reconcile first | Mitigated by design |
| R9 | SQLite concurrency with live observability | Lock errors, missed ingest | Single writer, short transactions; PostgreSQL recommended | Open |
| R10 | 1 vCPU/1 GB server | OOM kills ST or Django | Separate hosts or upgrade; no Celery on 1 GB | Open |
| R11 | Token exposure | Account compromise | Adapter excluded from token dir; no secrets in payloads | Mitigated by design |
| R12 | Local root compromise | Spoofed snapshots | Least privilege; mTLS/HMAC; audit | Residual |
| R13 | Manual broker activity misattributed to ST | Wrong P&L/ownership | Ownership attribution rules; `UNKNOWN` status | Open |
| R14 | Day rollover with unresolved positions | Orphaned risk | Rollover warning; manual review gate | Mitigated by design |
| R15 | No audit tamper-resistance | History could be altered | Append-only + restricted DB grants (future) | Open |

## 2. Assumptions

- ST continues to run unchanged on its host and remains authoritative.
- The adapter can read a narrow allowlist of ST files read-only.
- ST's JSON is written atomically enough to be read consistently; otherwise the adapter must detect
  and retry (partial-write detection via size/mtime stability).
- Broker read-only access is eventually permitted for reconciliation in 14C+.
- Users accept that ShareMarket cannot repair ST state or act on its behalf.

## 3. Decisions required from you

1. **Host layout:** same host or split (adapter on ST host, web stack elsewhere)?
2. **PostgreSQL timing:** now, or after 14G? (1 GB RAM is the constraint.)
3. **Broker read-only access:** is a read-only Kite session acceptable for reconciliation, or must
   reconciliation rely solely on ST-reported data initially?
4. **Reconciliation cadence:** 30 s, 60 s, or on-ingest only?
5. **Retention:** confirm 7-year financial retention and 30-day snapshot retention.
6. **Ownership attribution:** what tag/marker convention does ST use (order `tag`) that we can rely
   on for ownership?
7. **Snapshot transport:** pull-from-mount or push-mTLS (dependent on #1).
8. **P&L policy:** show realized P&L from broker fills only; suppress unrealized unless fresh marks?
9. **Cutover preference:** flat/EOD cutover acceptable?
10. **Index-avg:** confirm permanent PAPER with no future live path without a new approval.

## 4. Unresolved technical questions

- Exact ST JSON schema for `tool_positions_today.json` across versions (field drift).
- Whether ST writes JSON atomically or in place (affects read consistency).
- Whether `broker_duplicate_today.json` contains enough identifiers for ownership.
- Whether broker order `tag` survives and is queryable.
- Whether the broker allows simultaneous read sessions with ST's token.

## 5. What is explicitly NOT claimed

- No live integration exists.
- No broker reconciliation has run.
- No PostgreSQL/Celery/Redis deployment exists.
- No parity between platform ST and production ST beyond earlier paper tests.
- No security certification.
