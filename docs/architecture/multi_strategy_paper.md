# Multi-Strategy Paper Execution & Coexistence (Phase 12)

## Scope

ST (`st-daily-touch`) and Index-avg (`index-avg`) run concurrently in the same paper-only platform.
They share risk, execution, audit, notifications, market-data registry, instance/state storage and
idempotency; they do **not** share strategy state or trade lifecycle flags.

No broker, network, real credentials, real orders or live mode.

## Shared layers

| Layer | Behaviour across strategies |
|---|---|
| Risk | One engine; entries gated by entitlement, paper mode, quantity/value/instrument, user-level open positions and gross exposure; exits exempt (ADR-0025) |
| Execution | One pipeline: intent → validation → entitlement (entries) → risk → atomic paper materialization |
| Idempotency | DB `unique(user, idempotency_key)` + one-to-one paper order; keys include strategy kind and instance |
| Instances/state | Same models; namespace/key separated (`st/engine`, `index/engine`), CAS versioning |
| Audit/notifications | Same services; metadata/instance attribution |
| Market data | Registry with `fixture` (ST synthetic candles) and `index_fixture` (NIFTY daily/ticks) |

## Isolation boundaries

- State: namespace-per-strategy and per-instance rows; no cross-instance reads in engines.
- Orders: `PaperOrder.instance` and `OrderIntent.instance`; API/list views user-scoped.
- Idempotency: keys include instance ID; ST and Index keys cannot collide.
- Risk: per-intent limits are strategy-agnostic; open-position/gross-exposure limits are user-level
  across strategies (intentional shared exposure control).
- Failures: each strategy wrapper sets its own instance health/audit; a session failure is isolated.

## Deterministic session runner

`apps/strategy_runtime/paper_session.py`:

```python
PaperTask(kind="st"|"index", instance=..., at=..., events=..., clock=..., flush=True)
run_paper_session(tasks) -> list[result]
```

- Sequential in input order; no threads/background process.
- Per-task exceptions are caught, health set `FAIL`, audit `paper.session_error`, later tasks run.
- This is a manual/replay coordinator, not a scheduler. `DisabledSupervisor` remains unchanged.

## Risk boundaries (actual)

- **Per intent**: paper mode, quantity, order value, instrument type, entitlement (entries).
- **User-level across strategies**: open positions (derived from filled paper orders), gross exposure
  (cost basis), recent-intent rate.
- **Exit intents**: exempt from entry limits/entitlement, always allowed.
- **No** per-strategy exposure cap, no daily-loss enforcement, no account equity/margin model.

## Market-data coexistence

ST consumes candle APIs; Index consumes daily candles + normalized tick replay. They use separate
providers by default. NIFTY option metadata is present in the default fixture provider so central
execution validation can resolve instruments selected by the index provider. Synthetic data only;
invalid/missing data marks only the affected instance unhealthy.

## Failure isolation and recovery

- Strategy-level failures (missing provider, day skip, execution/risk rejection, state conflict) are
  isolated to the instance; later tasks continue.
- Shared database/SQLite write failure is platform-wide and cannot be isolated.
- Both strategies persist state and orders; replay uses stable idempotency keys. Recovery tests
  restart sessions with active positions without duplicate entries/exits.
- No autonomous restart; manual/replay only.

## Performance/concurrency

Tested sequentially: 4 instances (2 ST + 2 Index), 42 Index tick events + 2 ST steps, ~0.04 s in the
local test environment. SQLite is single-writer; no threaded concurrency or production scalability
claim. State uses `select_for_update`/CAS and DB uniqueness for duplicate prevention.

## Limitations

- Paper fills are optimistic (`immediate_full`); no spread/slippage/gap/liquidity/fees/margin.
- Daily-loss enforcement is not operational.
- No worker/scheduler; no broker reconciliation/SL-LIMIT.
- Synthetic fixtures only; real-market behaviour unverified.
