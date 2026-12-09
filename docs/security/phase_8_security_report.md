# Phase 8 — Security Report (Foundation)

**Not a VAPT assessment.**

## Controls implemented
| Control | Status |
|---|---|
| Object-level ownership (instances/intents/orders/notifications) | Implemented + tested |
| Tenant/user isolation | Scoped querysets + 404 on foreign objects |
| Entitlement enforcement (instance create/start, execution) | Implemented + tested |
| Live execution rejected (intent create, risk, execute) | Implemented + tested |
| Broker capability allowlist (no trading/market enable-able) | Preserved from Phase 6 |
| Idempotency (DB unique + atomic) | Implemented + tested |
| Decimal quantities/prices | Implemented |
| Risk fail-closed | Implemented (disabled/invalid/limits/mode) |
| Audit scrubbing of sensitive metadata | Implemented + tested |
| Audit read-only, admin-permission gated | Implemented + tested |
| No broker/network/market calls | Verified (no code paths; tests) |
| Paper vs live labeling | UI labeled; `mode` stored |

## Executed security tests (passing)
Unauthenticated → 401 on new endpoints; cross-user instance/intent/paper-order access → 404;
normal user denied audit list (403), admin allowed; live-mode intent/instance rejected (400);
risk rejection persists and blocks order creation; entitlement required for execution; duplicate
idempotency returns same intent/order; sensitive audit metadata redacted; notifications scoped.

## Residual risks / limitations
- Paper fills are simulated; not comparable to real execution.
- `max_daily_loss` stored but not enforced (no P&L ledger yet).
- SQLite concurrency limits under load; PostgreSQL recommended for production.
- No real market data/broker; no reconciliation; no live path.
- Audit retention/tamper-resistance not implemented (DB rows append-only via app APIs only).
- Not a sandbox for plugins; plugin execution remains future work.
