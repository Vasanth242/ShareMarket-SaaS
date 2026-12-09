# Strategy Integration

## Purpose
Integrate the two original strategies **without modifying their trading logic**. Integration happens
in an adapter/plugin layer around the original behavior.

## Status
`strategy_sources/` is currently **absent** from the repository. Per project policy, concrete logic
analysis is **BLOCKED** until source is provided (see `docs/strategy_analysis/*`). Nothing about the
strategies' entry/exit/SL/target/trailing/sizing is assumed or fabricated here.

## Preservation rules (mandatory)
Do not silently change: entry conditions, exit conditions, stop-loss, targets, trailing stops,
position sizing, order placement, market/time filters, instrument selection, indicators, signal
generation, or other strategy-specific behavior.

If a change is unavoidable for integration, produce an explicit **change report** with:
original behavior, required modification, reason, risk, expected effect, tests performed, and whether
trading behavior is affected.

## Integration approach (per strategy)
1. **Analyze original** source → document in `strategy_analysis/<strategy>_analysis.md`.
2. **Extract boundary** — wrap original logic behind the plugin contract; inject platform services
   (`ctx.broker`, `ctx.market_data`, `ctx.risk`, `ctx.execution`) via dependency injection instead of
   direct SDK/global use.
3. **Config schema** — derive from original configuration; defaults must be paper-safe.
4. **Plugin implementation** — implements `StrategyPlugin`; delegates to preserved original logic.
5. **Simulated execution** — connect to `SimulatedBroker`; no live trading.
6. **Regression tests** — deterministic fixtures + recorded broker responses; compare original vs
   integrated behavior for parity.
7. **Document** — change report (if any) + integration notes.

## Original files are read-only
`strategy_sources/` is never edited. Any required adaptation is implemented in the integration layer
or an approved copy, with documentation.

## Per-strategy deliverables
For each of Daily and Index: original architecture, trading logic, dependencies, broker interaction,
configuration, risks, integration boundary, adapter, plugin contract impl, user config, execution
lifecycle, testing strategy, simulation validation.

## Change report template
```
### Change Report — <strategy> — <id>
Original behavior:
Required modification:
Reason:
Risk:
Expected effect:
Trading behavior affected? (yes/no):
Tests performed:
```
