# ST Daily Touch — Platform Integration

Phase 9 integrates `STdailytouchzerodha` as a **trusted platform plugin**, paper-only. The original
repository is unchanged and is **not** a runtime dependency; it is a behavioural reference.

## Components
| Piece | Location |
|---|---|
| Pure parity math | `backend/apps/strategy_st/parity.py` |
| Config schema + defaults | `apps/strategy_st/config.py` |
| Plugin (Phase 5 contract) | `apps/strategy_st/plugin.py` |
| Registration at startup | `apps/strategy_st/bootstrap.py` |
| Deterministic engine (orchestration) | `apps/strategy_st/engine.py` |
| Controlled step + snapshot API | `apps/strategy_st/views.py`, `urls.py` |
| Catalogue seed | migration `strategy_st/0001_seed_strategy` |
| Tests | `apps/strategy_st/tests/` |

## Plugin
`StDailyTouchPlugin` (`plugin_id`/`strategy_slug` = `st-daily-touch`, v1.0.0, contract 1.0) is
registered in the trusted registry. It declares required interfaces (config, logger, clock, market
data, execution, risk, state, notifications) and is paper-only. Configuration is a JSON Schema with
defaults taken from the original constants; it is validated on instance creation/configuration.

## Extraction vs orchestration
- Pure calculations extracted/reimplemented and parity-tested against the original: ATR,
  SuperTrend, candle body/range/close-location, average volume, SL-LIMIT tick pricing, targets,
  candle-derived stop, risk %, and the margin-based even-quantity sizing (approximated).
- Orchestration (watchlist → reclaim/fast-recovery/immediate/breakout → management) is implemented
  in `engine.py` behind the plugin, emitting **order intents** only.
- The original modules are never imported.

## Market data
The engine consumes the Phase 8 `MarketDataProvider` (daily + 5-minute + 1-minute). Default provider
is the synthetic fixture; a configured `marketdata_provider` allows deterministic scenario tests.
Instrument universe is a configured list (default `["NSE:DEMO-EQ"]`) rather than the live F&O
universe — an explicit adaptation documented in the parity report.

## Configuration (highlights)
ST period/multiplier, SL buffer, reclaim/breakout/immediate/fast-recovery filters, timing windows
(09:30–14:30 watchlist, 09:35 min entry, 14:30 cutoff, 15:10 EOD, 12:00 immediate cutoff), risk cap
1.20%, targets 1%/2% with 50% partial, margin budget ₹10,000 with an assumed MIS leverage (paper
approximation). Omitted: Telegram, browser/Selenium auth, IP-whitelist automation, systemd,
scan-interval scheduling, and the original live/paper switch (platform is paper-only).

## State
Persisted per instance in the Phase 8 state store (`namespace="st"`, key `engine`, optimistic
version): trade date, daily ST cache, waiting reclaim/breakout, live trades, completed set,
last processed candle timestamps, and per-day entry locks. This replaces the original JSON position
file + SQLite daily-entry lock as the *authoritative* store; platform DB idempotency replaces the
lock for duplicate prevention.

## Order-intent mapping
| Strategy action | Intent type | Side | Order type | Price |
|---|---|---|---|---|
| Entry (LONG) | ENTRY | BUY | MARKET | entry reference |
| Entry (SHORT) | ENTRY | SELL | MARKET | entry reference |
| Target-1 partial (50%) | PARTIAL_EXIT | opposite | MARKET | target1 |
| Initial SL hit | STOP_LOSS | opposite | MARKET | current SL |
| Cost-SL / Target-2 / EOD | EXIT | opposite | MARKET | trigger/close |

All intents go through `apps.execution` (validation → entitlement → central risk → idempotency →
paper fill). The strategy never calls a broker.

## Risk integration
Strategy keeps its internal risk% filter (behavioural parity). The **platform risk gate remains
authoritative** (paper-only, order value, quantity, instrument type, open positions, rate). Risk
rejection prevents paper materialization; the engine records a `REJECTED` action. `max_daily_loss`
is stored but not enforced (documented gap, not claimed).

## Lifecycle / health / step
Instance must be `RUNNING`. There is no background scheduler/worker; a controlled **paper step**
(`POST /api/v1/strategy-st/instances/<id>/step/`) advances the deterministic engine at a supplied
timestamp. Snapshot endpoint exposes state. Health is set `OK`/`DEGRADED` after a step. This is a
deliberate Phase 9 limitation.

## Security / isolation
Ownership-scoped APIs, entitlement checks (instance create/start + execution), no credentials or
broker access in the plugin, audit + in-app notifications for entries/exits, idempotent intents.

## Explicitly not done
Live trading, broker connectivity, real market data, broker SL-LIMIT placement/verification,
Selenium/browser auth, IP automation, systemd, workers, Index-avg integration.
