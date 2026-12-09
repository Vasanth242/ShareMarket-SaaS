# Plugin Architecture

## Goal
Add a new strategy without changing authentication, users, subscriptions, navigation, broker
architecture, or core database schema. The core depends only on a **stable strategy contract**.

## The strategy contract
Every strategy plugin implements the abstract `StrategyPlugin` (ABC) and declares typed metadata.
Configuration is a **JSON Schema** (generated from a Pydantic model) so the UI can render and validate
forms dynamically.

### Interface surface
| Member | Kind | Purpose |
|---|---|---|
| `plugin_id` | str (stable slug) | unique identity; used in entitlements |
| `name`, `version`, `description` | str | display + versioning |
| `supported_markets`, `supported_instruments` | list | capability declaration |
| `required_dependencies` | list | review-time declaration |
| `config_schema` | dict (JSON Schema) | drives UI + server validation |
| `default_config` | dict | defaults (never auto-enables live) |
| `validate_config(cfg)` | method | semantic validation beyond schema |
| `on_init(ctx)` | lifecycle | build resources, no trading |
| `on_start(ctx)` | lifecycle | begin |
| `on_stop(ctx)` | lifecycle | graceful shutdown, flush state |
| `generate_signals(ctx)` | method | pure signal production |
| `manage_trades(ctx)` | method | SL/target/trailing/exit decisions |
| `health()` | method | health snapshot |
| `parse_state(raw) / dump_state()` | methods | persistence |

`ctx` (`StrategyContext`) is the **only** way a plugin reaches the platform: broker client, market
data, risk gate, execution client, logger scoped to the strategy, notification client, config, and a
read-only view of its own state. Plugins cannot import platform internals directly.

> The contract is derived from actual strategy needs once source is analyzed; the initial interface
> above is the baseline and is finalized in `strategy_analysis/*` + Phase 7. No behavior is inferred
> from the original strategies without source.

## Registry & discovery
- **Declaration:** `@register_strategy` decorator, or Python entry-point group
  `trading.strategies`.
- **Registration:** on startup the registry enumerates trusted, installed plugin packages only.
- **Validation:** metadata completeness, schema validity, contract conformance, supported-version
  check. Invalid plugins are rejected and recorded, never executed.
- **Versioning:** `(plugin_id, version)`; a `StrategyVersion` record is created per release.
- **Trust gate:** no arbitrary ZIP upload/execution. Deployment is via reviewed, installed packages
  with a signed-off record (see security). "Approved plugin deployments" is an admin concept.

## Lifecycle
`DISCOVERED → REGISTERED → VALIDATED → CONFIGURED → ACTIVE ⇄ PAUSED → STOPPED → (FAILED)`
A **StrategyInstance** (per user + strategy + profile) binds a config to a worker.

## Worker integration
The supervisor starts one worker process per active instance, passes `instance_id`, loads the plugin
by id/version, builds `StrategyContext`, then drives the loop. Heartbeats and status are written to
the DB (`StrategyWorker`). Duplicate instances for the same (user, strategy, profile) are prevented
by a unique constraint + lease.

## Diagram B — Plugin lifecycle & integration

```mermaid
flowchart LR
    SRC["Trusted plugin package\n(implement StrategyPlugin)"] --> DISC["Discovery\n(decorator / entrypoint)"]
    DISC --> REG["Registry"]
    REG --> VAL["Validation\n(metadata, schema, contract)"]
    VAL -->|invalid| REJ["Rejected + audited"]
    VAL -->|valid| VER["StrategyVersion\n(plugin_id, version)"]
    VER --> INST["StrategyInstance\n(user + profile + config)"]
    INST --> SUP["Worker Supervisor"]
    SUP --> WK["Worker process"]
    WK --> CTX["StrategyContext\n(broker, market data, risk,\nexecution, notify, logger)"]
    CTX --> LOOP["generate_signals →\nmanage_trades →\nrisk gate → execution"]
    LOOP --> MON["Health / heartbeat"]
    SUP -->|stop signal| STOP["on_stop → graceful shutdown"]
```

## Adding a strategy (checklist)
1. Implement `StrategyPlugin` + metadata + Pydantic config schema.
2. Use `ctx.broker`, `ctx.market_data`, `ctx.risk`, `ctx.execution` only.
3. Provide `default_config` that is **paper-safe** (live off).
4. Pass contract tests + strategy regression tests (Phase 7/11).
5. Register plugin; declare subscription requirement in admin.
6. Install as reviewed package; no core code changes.
