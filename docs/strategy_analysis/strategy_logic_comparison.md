# Strategy Logic Comparison

> **SUPERSEDED (Phase 7):** See `strategy_comparison.md` for the source-backed comparison. This file
> is retained as historical Phase 1 scaffolding.

## Purpose
Document how the two strategies differ so the platform does not assume shared execution behavior.

## Comparison matrix (fill from source)
| Dimension | Daily Strategy | Index Strategy | Shared? |
|---|---|---|---|
| Market / universe | | | |
| Instrument selection | | | |
| Signal generation | | | |
| Entry conditions | | | |
| Exit conditions | | | |
| Stop-loss method | | | |
| Targets | | | |
| Trailing stop | | | |
| Position sizing | | | |
| Order types | | | |
| Market/time filters | | | |
| Indicators | | | |
| Scheduling | | | |
| State persisted | | | |
| Broker calls | | | |
| Failure handling | | | |
| Notifications | | | |

## Platform implications
- Shared abstractions required (broker, market data, execution, risk).
- Strategy-specific config schemas (must differ; do not force-unify).
- Separate worker types / scheduling per strategy.
- Independent regression suites.

## Conclusion
Pending source. No assumption that the strategies share execution behavior (explicitly per project
rules).
