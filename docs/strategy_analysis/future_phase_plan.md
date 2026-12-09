# Future Phase Plan (recommended, evidence-based)

> Phase 7 completes analysis only. Each phase below is a separate approval gate. No live trading is
> enabled without explicit, separate authorization.

## Phase 8 — Strategy Integration Foundation
Add the platform interfaces the strategies actually need (interfaces + paper implementations, **no
live trading**):
- Market data layer: historical candles (daily/5-min/1-min), instrument master, quotes/LTP, streaming
  abstraction (Protocol + SimulatedProvider).
- Broker contract extensions: instrument master, historical, quote/ltp, order margins, order
  history/fills, funds; extend capability model (still disabled for live).
- Execution engine skeleton: order intents, state machine, idempotency, idempotency keys, paper broker
  execution, reconciliation hooks.
- Risk gate skeleton: limits, duplicate prevention, session windows.
- Strategy instance/profile model + `strategy_runtime` supervisor (DB-backed, cross-platform).
- Persistent audit/event log; notification service interface.
- Market-data/broker/execution/risk interfaces injected into `StrategyContext` (implementations may be
  simulated/disabled).
Deliverables: interfaces, models/migrations, tests, ADRs. No real strategy, no broker calls.

## Phase 9 — STdailytouchzerodha plugin integration (paper-only)
- Extract & parity-test pure math; implement `st-daily-touch` plugin against Phase 8 interfaces.
- Reproduce watchlist/reclaim/breakout/exit orchestration; emit intents only.
- Config schema + defaults (paper-safe); per-instance state + recovery semantics.
- Explicit change report (structure adapted, rules preserved) + parity fixtures.
- Paper execution via SimulatedBroker (execution simulation). No live broker, no real orders.

## Phase 10 — Strategy behavior parity & paper validation
- Golden-candle parity tests, order-intent sequence tests, SL-LIMIT pricing parity, sizing parity.
- Deterministic paper runs; replay harness; reconciliation/recovery tests.
- Reconcile backtest-vs-live divergences (accuracy filters, EOD time, sizing model) and document the
  authoritative behavior.

## Phase 11 — Index-avg plugin integration (paper-only)
- Extract & parity-test reference/trailing/signal math; implement `index-options` plugin.
- Instrument/contract selection via market data; streaming interface; intents only.
- Add deliberate recovery/state (documented extension) with tests.
- Config schema + defaults; paper-only.

## Phase 12 — Multi-strategy paper execution
- Central risk + execution coordinating multiple instances/users; isolation, quotas, daily loss,
  duplicate prevention, reconciliation, kill switch.
- Multi-user entitlement enforcement end-to-end; observability; audit.

## Later phases (separate approval)
1. **Broker authentication** (real Zerodha session, encrypted tokens, reauth, IP handling) — replacing
   Selenium automation with a supported flow.
2. **Real market data** (live quotes/stream, historical) with integrity checks.
3. **Broker reconciliation** and order-state hardening.
4. **Controlled live trading** (explicit authorization, risk caps, kill switch, canary).
5. **Advanced monitoring/alerting**, operations runbooks.
6. **Security hardening + VAPT**, dependency scanning, secrets/KMS, backups.
7. **Production deployment** (Windows/Linux/Docker), load and failure testing.

## Mandatory gates
- Live trading disabled until a dedicated authorization + validation phase.
- Strategy source preservation: originals untouched; parity evidence required before any paper/live
  execution.
- Any structural adaptation of strategy code requires an explicit change report and approval.
