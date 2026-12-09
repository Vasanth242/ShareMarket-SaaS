# Plugin Contract Compatibility (Phase 5)

Verified against the implemented contract in `backend/apps/plugins/contract.py` and
`context.py` (not just documentation).

## Existing contract (actual)
`StrategyPlugin` ABC: `metadata` (abstract), `validate_config` (JSON Schema), `initialize(context)`,
`configure(config)`, `on_start()`, `on_stop()`, `reset()`, `health()`, `cleanup()`.
`PluginMetadata`: `plugin_id`, `name`, `description`, `plugin_version`, `strategy_version`,
`provider`, `strategy_slug`, `contract_version`, `config_schema`, `default_config`, `capabilities`,
`required_interfaces`, `optional_capabilities`.
`StrategyContext`: `strategy_id`, `strategy_slug`, `instance_id`, `user_id`, `config`, `clock`,
scoped `logger`, `entitlements`; future `market_data`, `broker`, `risk`, `execution`,
`notifications`, `state` are **None Protocol stubs**.
Registry lifecycle: REGISTERED→VALIDATED→INITIALIZED→READY⇄DISABLED / ERROR.

## STdailytouchzerodha mapping
| Contract element | Proposed mapping |
|---|---|
| `plugin_id` / `strategy_slug` | `st-daily-touch` / catalogue slug (must be created in Phase 4 catalogue) |
| `plugin_version` / `strategy_version` | independent semver (e.g. 1.0.0 / 1.0.0) |
| `contract_version` | `1.0` |
| `config_schema` | JSON Schema for all constants in baseline (ST params, windows, filters, targets, sizing, cushion) with defaults |
| `default_config` | Original live constants (paper-safe: live disabled at platform level) |
| capabilities | initialize, configure, start, stop, health, cleanup |
| required_interfaces | config, logger, clock, **market_data, broker, state, execution, notifications** |
| `initialize(ctx)` | build strategy state machine; **no trading** |
| `configure(cfg)` | validate schema |
| `on_start/on_stop` | loop lifecycle only (execution engine performs orders) |
| `health()` | watchlist/live-trade counts, last scan time, protection state |

### Gaps
- **No market-data interface implemented** (historical/5-min/1-min candles, instrument master).
- **No broker gateway** exposed to plugins (context `broker=None`); needed for quotes/margins/orders.
- **No state store** interface; original uses JSON+SQLite.
- **No execution service**; original submits orders directly.
- **No notification service**; original uses Telegram directly.
- **No risk service**; original enforces risk/sizing inline.
- **No instance/scheduler model**; original is a long-running loop with its own session controller.
- Binary/browser login and IP-whitelist automation are **outside** the plugin contract and must not be
  part of a plugin.

## Index-avg mapping
| Contract element | Proposed mapping |
|---|---|
| plugin_id / strategy_slug | `index-options` / catalogue slug |
| config_schema | strike step, cap multiplier, lots, attempts, simultaneity window, SL/T1/trail/times |
| required_interfaces | config, logger, clock, **market_data (stream), broker, execution, notifications, state** |
| lifecycle | initialize (instrument/contract selection), configure, start (subscribe ticks), stop, health |

### Gaps
- **Streaming market data** contract absent (websocket ticks/depth) — required for signals.
- **Quote/ask sense** capability absent from broker contract.
- **Instrument master** and **option contract selection** helpers absent.
- **Execution** absent (order intents + fills).
- No recovery/state model in the original; platform must define one deliberately.

## Conclusion
The Phase 5 contract is structurally suitable (metadata, schema, lifecycle, context), but the
platform is missing the **interfaces the strategies actually need** (market data, broker gateway,
execution, risk, state, notifications, instances/scheduler). Phase 8 must add these interfaces
(without enabling live trading); Phase 9/11 implement plugins against them. No plugin-contract
changes are required for Phase 7.
