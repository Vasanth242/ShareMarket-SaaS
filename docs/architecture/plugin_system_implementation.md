# Strategy Plugin System — Implementation (Phase 5)

Establishes the reusable plugin contract, registry, versioning, configuration schema and lifecycle
so future strategies integrate without changing the core. **No trading, broker, market-data or
execution code.** Independent of the Daily/Index strategies (not inspected).

## Components
- **Contract** (`apps/plugins/contract.py`): `StrategyPlugin` ABC + `PluginMetadata` + `PluginHealth`.
- **Versioning** (`versioning.py`): `PLUGIN_CONTRACT_VERSION = "1.0"`, semver parsing, contract
  compatibility.
- **Config validation** (`config.py`): JSON Schema via the `jsonschema` library (Draft 7).
- **Context** (`context.py`): explicit `StrategyContext` + future interface Protocols.
- **Registry** (`registry.py`): trusted, in-process registration + lifecycle state machine.
- **Built-ins** (`builtin/`): two dummy plugins.
- **Bootstrap** (`bootstrap.py`): registers dummies and drives them to READY (no trading).
- **APIs**: plugin metadata/status/schema/validation/health; strategy catalogue joined with plugins.

## Plugin contract
Every plugin implements:
- `metadata` → `PluginMetadata` (validated).
- `validate_config(config)` (JSON Schema, inherited).
- `initialize(context)`, `configure(config)`, `on_start()`, `on_stop()`, `reset()`, `health()`,
  `cleanup()`.
`on_start/on_stop` are contract-only in Phase 5 and perform no trading.

## Metadata (validated)
`plugin_id` (slug), `name`, `description`, `plugin_version` (semver), `strategy_version` (semver),
`provider`, `strategy_slug`, `contract_version`, `config_schema`, `default_config`, `capabilities`,
`required_interfaces`, `optional_capabilities`.

Validation rejects: bad identifiers, invalid semver, incompatible contract version, unknown
capabilities/interfaces, non-object schemas, and defaults that violate the schema.

## Versioning policy
- **Platform contract version** (`1.0`) is separate from **plugin implementation version** and
  **strategy version**.
- Compatibility: same major, plugin minor ≤ platform minor. Breaking contract changes bump the
  major; old plugins become incompatible and must be updated.
- Only one implementation version per `plugin_id` is registered at a time; multiple-version
  coexistence is a documented future capability. No migration framework yet.

## Configuration schema & validation
JSON Schema (Draft 7) supports string/integer/number/boolean/enum/required/min/max/length/patterns/
nested objects, with defaults. Validation returns a list of human-readable errors. Reusable by
future frontend configuration screens. Configs are validated before they are applied; a plugin is
never configured with invalid data.

## Lifecycle state model
```
REGISTERED → VALIDATED → INITIALIZED → READY ⇄ DISABLED
                                     ↘ ERROR (any failure; terminal until re-register)
```
Transitions are validated by the registry; invalid transitions raise `PluginStateError`.
`READY` means "validated and configured", **not** "executing". Execution/instance status is a
separate future concern.

## StrategyContext
Explicit, frozen dataclass: `strategy_id`, `strategy_slug`, `instance_id`, `user_id`, `config`,
`clock`, scoped `logger`, and an `entitlements` checker. Future capabilities (`market_data`,
`broker`, `risk`, `execution`, `notifications`, `state`) are `Protocol` stubs defaulting to `None`.
No Django models, ORM session, request object, environment variables, secrets or broker credentials
are exposed.

## Registry
- Trusted, **explicit** registration only; duplicate `plugin_id` rejected.
- `get`, `all`, `ids`, `exists`, `find_by_strategy_slug`.
- Lifecycle: `validate`, `initialize`, `configure`, `disable`, `enable`, `health`, `cleanup`.
- No arbitrary import, ZIP upload, marketplace or dynamic loader.

## Strategy catalogue integration
The Phase 4 `Strategy` model remains the catalogue identity (unchanged). Plugins declare
`strategy_slug`; the catalogue API joins `Strategy` rows with the matching plugin record. No new
catalogue fields were required, no duplicate model.

## Entitlement integration boundary
`StrategyContext.entitlements` is a read-only `PlatformEntitlementChecker` delegating to the Phase 4
central entitlement service. Future instance creation must follow: authentication → authorization →
strategy availability → plugin compatibility → config validation → **entitlement validation** →
future risk → future execution authorization. Phase 5 implements none of that flow and creates no
instances.

## Dummy plugins
- `demo-momentum` (v1.0.0): symbol/lookback/enabled/mode(PAPER).
- `demo-mean-reversion` (v1.2.0): label/threshold/risk_percent.
They demonstrate metadata, schemas, config validation, lifecycle, health and errors. They never
access brokers, markets, orders or trading logic. `seed_demo_catalogue` adds matching catalogue rows
(dev data; never subscriptions/entitlements).

## API endpoints
| Method | Path | Notes |
|---|---|---|
| GET | `/api/v1/plugins/` | registered plugins + state/compatibility |
| GET | `/api/v1/plugins/<id>/` | detail + health |
| GET | `/api/v1/plugins/<id>/schema/` | config schema + required |
| POST | `/api/v1/plugins/<id>/validate-config/` | `{config}` → `{valid, errors}` |
| GET | `/api/v1/plugins/<id>/health/` | health |
| GET | `/api/v1/strategies/` | catalogue joined with plugin info |
| GET | `/api/v1/strategies/<slug>/` | catalogue detail |

All require authentication. No instance/execution endpoints.

## Security summary
Only trusted, explicitly registered plugins; no arbitrary code execution; no filesystem/env/db in
the context; no secrets in metadata; config + compatibility validated; safe error messages.
**This is not a sandbox.** See `docs/security/phase_5_plugin_threat_model.md`.
