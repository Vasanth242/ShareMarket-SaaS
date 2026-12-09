# ADR-0018 — Strategy plugin contract, registry, and JSON-Schema config

**Status:** Accepted (Phase 5)

## Context
Multiple strategies must integrate without core changes, but no strategy execution, broker or
market data is in scope yet. Must stay independent of Django/ORM/HTTP and of the Phase 4 internals.

## Decision
- Abstract `StrategyPlugin` contract + validated `PluginMetadata`.
- Trusted, in-process `PluginRegistry` with an explicit lifecycle state machine
  (REGISTERED→VALIDATED→INITIALIZED→READY⇄DISABLED, ERROR).
- JSON Schema (Draft 7 via `jsonschema`) for configuration; no custom validator.
- `StrategyContext` exposing only explicit capabilities (clock, logger, read-only entitlement
  checker; future interfaces as Protocol stubs/None).
- Contract versioning: same major + plugin minor ≤ platform minor.
- Explicit registration only; no dynamic/ZIP/marketplace loading.

## Consequences
- Adding a strategy = implement contract + register; core untouched.
- Config UIs can reuse the published schema.
- Same-process plugins are trusted code, **not** sandboxed; isolation is documented as future work.
- One version per plugin id for now; multi-version coexistence deferred.
