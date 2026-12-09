# Proposed Integration Architecture (Per Strategy)

> Design only. No integration, plugin implementation, broker enablement or trading is performed in
> Phase 7. Original strategy repositories remain untouched.

## Core constraint discovered
Both original projects are **monolithic scripts tightly coupled to Kite and to import-time side
effects**:
- `scanner_FNO_reclaim_live-1min.py` calls `kite = get_kite()` at **module import** (line ~157) and
  `order_manager` is instantiated with that global; importing it would attempt broker authentication.
- `order_manager.py` imports `config.send_telegram` and expects a live `kite`.
- `Index-avg/ignite_zerodha.py` constructs `KiteConnect`/`KiteTicker` inside classes/main; still
  hardcoded to Kite with no dependency injection.
- Backtests instantiate `KiteConnect` and read env at import.

Therefore a naive "wrapper that injects the platform BrokerClient" is **not possible without modifying
the originals** (forbidden). Relying on running the originals as subprocesses would bypass platform
authorization/risk/execution and is rejected.

### Recommended preservation strategy
**Extract-and-parity** (platform-owned):
1. Keep originals as read-only reference.
2. Create platform-owned **pure-function modules** that reproduce exact indicator/quality/pricing/
   sizing math (Supertrend+ATR, body/range/close-loc, SL-LIMIT Decimal pricing, PnL, margin sizing),
   verified against the originals' isolated tests and new golden fixtures.
3. Reimplement only the **orchestration/state machine** behind the Phase 5 plugin contract, emitting
   **order intents** to the central execution engine (which owns broker calls/risk/idempotency).
4. Produce an explicit **change report** documenting that structure (not trading rules) changed, with
   parity evidence. Trading rules are preserved; the code is adapted to the platform.

This is a deliberate architectural decision requiring approval in Phase 9/11.

## Shared integration pipeline (future)
```
Scheduler/Supervisor → StrategyInstance (user + config + entitlement)
  → Plugin.initialize(context) → Plugin.on_start()
  → MarketData (historical + stream) → signals
  → OrderIntent → RiskGate → ExecutionEngine (idempotency, broker/paper) → Order/Trade/Position
  → Notifications/Audit → Reconciliation/Recovery
```

## STdailytouchzerodha — proposed plugin (`st-daily-touch`)
- **Reused from platform:** auth/RBAC, entitlements, broker connection + encrypted creds, plugin
  registry/context, notifications, audit, future risk/execution/market-data/state.
- **Extracted & parity-tested:** `calculate_atr`, `compute_supertrend`, quality helpers
  (`candle_body_pct`, `close_location_pct`, `candle_range_pct`, `avg_previous_volume`),
  `_calculate_sl_limit_prices_decimal`, margin-sizing search, PnL leg computation.
- **Re-implemented orchestration:** watchlist (daily ST touch on 5-min), reclaim/fast-recovery/
  immediate/breakout state machine, 1-min exit monitoring, EOD. Behavior fixed by the baseline and
  golden tests.
- **Replaced:** JSON/SQLite daily locks → DB-backed idempotency + unique constraints; direct Kite
  orders → `ExecutionEngine` intents; `get_kite`/Selenium/TOTP login → platform broker auth (future);
  Telegram direct → `NotificationService`; systemd controller → platform scheduler.
- **Config schema:** all baseline constants, JSON-Schema validated, paper-safe defaults (live off).
- **State:** per-instance state store; recovery verifies broker positions + SL protection before any
  management, mirroring critical-protection semantics.
- **Parity:** re-run original isolated tests against extracted math; golden candle fixtures for
  ST/touch/reclaim/breakout; order-intent sequence tests.

## Index-avg — proposed plugin (`index-options`)
- **Reused:** platform services as above.
- **Extracted & parity-tested:** `round_up_strike`, `round_to_tick`, reference calculation, signal
  decision (opening/cross/simultaneous), trailing-ladder calculation, forced-exit timing.
- **Re-implemented orchestration:** contract selection (instrument master via MarketData), tick
  subscription, entry with ask-cap/repricing, SL placement/trailing, forced exit.
- **Replaced:** direct KiteTicker → `MarketDataStream` interface; LIMIT/SL/MARKET direct calls →
  execution intents; env access token → platform broker connection; Telegram → NotificationService.
- **State/recovery (new, deliberate):** original has none. Platform adds per-instance reconciliation
  and safe startup gating; this is an explicit behavior extension requiring approval and tests.
- **Config schema:** constants above; paper-safe defaults.

## Entitlement & authorization
Plugins never check purchase state themselves; the platform calls
`entitlements.assert_entitled(user, strategy_slug)` before instance creation/start/execution.

## Risk & execution mediation
Plugins emit `OrderIntent`s only. The central risk gate validates limits/idempotency; the execution
engine submits to the broker (or paper), tracks orders/fills/positions, reconciles ambiguous states,
and enforces live-trading gates. Plugins never receive broker credentials or a direct broker client.

## Isolation (multi-user)
Per-instance identity (`user`, `strategy`, `config profile`), per-instance state namespace,
per-instance logging, resource/supervisor isolation via `strategy_runtime`; broker connections are
per-user (Phase 6) and scoped by ownership.

## Testing / parity strategy
- Golden fixtures from candle/tick data (deterministic).
- Port original isolated tests for extracted math.
- Intent-level tests: exact order sequence/SL prices/targets/exits.
- Recovery tests: restart, ambiguous exit, SL protection failure.
- Paper end-to-end via SimulatedBroker (connection-only today; needs execution simulation later).

## Explicitly out of scope for Phase 7
Implementation, plugin registration of real strategies, enabling broker capabilities, market data,
orders, workers, live trading.
