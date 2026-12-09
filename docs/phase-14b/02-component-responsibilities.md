# 02 — Component Responsibilities

## 1. Responsibility matrix

| Concern | ST standalone | Adapter | Django | Celery/Redis | PostgreSQL | Frontend |
|---|---|---|---|---|---|---|
| Broker authentication | **Owner** | None | None | None | None | None |
| Market scanning | **Owner** | None | None | None | None | None |
| Signal generation | **Owner** | None | Paper only | None | None | None |
| Live order submit/modify/cancel | **Owner** | None | **Never** | Never | None | Never |
| SL-LIMIT protection | **Owner** | Observe | Display | None | Store | Display |
| Daily entry lock | **Owner** | Summarize | Store copy | None | Store | Display |
| Runtime state files | **Owner** | Read-only | None | None | None | None |
| Snapshot production | Source | **Owner** | Consume | None | None | None |
| Snapshot validation | None | Basic | **Authoritative** | None | None | None |
| Ledger | None | None | **Owner** | None | Store | Display |
| Reconciliation | None | None | **Owner** | Schedule (future) | Store | Display |
| Risk evaluation (read-only) | None | None | **Owner** | Future | Store | Display |
| Paper execution | None | None | **Owner** | None | Store | Display |
| RBAC/entitlements | None | None | **Owner** | None | Store | Enforce UI |
| Audit | File logs | Local log | **Owner** | None | Store | Admin view |

## 2. Adapter responsibilities (narrow by design)

**Must:** read a fixed allowlist of ST state files with read-only permissions; validate schema;
redact non-allowlisted fields; compute content hash; write an atomic snapshot with sequence number
and capture time; expose it over an authenticated channel; log locally; report its own health.

**Must not:** import ST modules; read `tokens/access_token.json`; write any ST file; call Kite;
trigger scans; run `restore_tool_order()`; send Telegram; start/stop services.

## 3. Django responsibilities

- Validate snapshot schema, version, sequence monotonicity, integrity hash, and timestamp.
- Reject (do not partially accept) invalid snapshots; record a rejected-ingest audit event.
- Persist normalized positions/orders/protection status plus a raw snapshot for forensics.
- Maintain the append-only ledger and deduplicate by stable event key.
- Compute reconciliation issues; never repair.
- Enforce tenant/ownership and entitlements on every read.
- Never expose broker tokens, ST tokens, or secrets.
- Never mark data "fresh" when it is stale.

## 4. Failure modes by component

| Component fails | Effect | Detection | Safe behavior |
|---|---|---|---|
| ST crashes | No new state/orders | Heartbeat/snapshot age | Show ST DOWN; positions STALE; alert |
| Adapter dies | No new snapshots | Missing heartbeat | Show INTEGRATION DOWN; last snapshot STALE |
| Django down | No dashboard/ingest | Nginx 502/health | ST unaffected; adapter spools |
| Redis down (future) | No scheduled reconciliation | Job lag | On-demand reads still work; flag job lag |
| PostgreSQL down | Read/write unavailable | Connection errors | 503; no partial writes; no fabricated data |
| Snapshot invalid | Ingest rejected | Validation errors | Keep last good snapshot marked STALE |
| Broker unreachable | Protection unverifiable | Broker health | UNPROTECTED/UNKNOWN; alert; no action |

## 5. Concurrency ownership

- ST owns all state mutations for live trading.
- Adapter is a single-writer to its spool.
- Django is the single writer to PostgreSQL records it owns.
- Celery (future) must use row locks/`SELECT ... FOR UPDATE SKIP LOCKED` and idempotent handlers.
- No two components write the same runtime file.

## 6. Boundary rules (enforced in review/tests)

1. No `apps.*` module imports anything from `STdailytouchzerodha`.
2. No Django code path can reach `kiteconnect`.
3. No API endpoint mutates ST state.
4. Snapshot ingest is the only inbound integration path in the initial design.
