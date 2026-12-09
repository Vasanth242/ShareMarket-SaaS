# Integration Risks

> **STATUS: partially BLOCKED — strategy-specific risks require source.** Structural/platform risks
> are enumerated now; strategy-specific risks are added after source inspection.

## Structural / platform risks
| Risk | Impact | Mitigation |
|---|---|---|
| Strategy source unavailable at integration time | Cannot validate parity | Block integration until source present; never assume |
| Rewriting logic during adapter extraction | Silent behavior change | Adapter/wrapper only; change reports; regression tests |
| Broker SDK leakage into strategy | Coupling, bypass of risk | Inject `ctx.broker`; ban direct SDK imports |
| Live defaults inherited from original config | Unintended live trading | Force paper-safe platform defaults; live off |
| Duplicate worker / restart duplication | Double orders | DB lease + idempotency keys |
| SQLite write contention with workers | Missed heartbeats/latency | Low write rate; migrate trigger to Postgres |
| Broker timeout ambiguity | Duplicate/unknown orders | `UNKNOWN` state + reconciliation, no blind retry |
| Timezone/market-hours mismatch | Wrong execution window | Explicit timezone config; validation |
| Exception swallowing in original | Silent failures | Wrap + surface; structured logging |
| Secrets in original config | Credential exposure | Move to broker connection; encrypt; never log |

## Strategy-specific risks
- **BLOCKED** — fill after `daily_strategy_analysis.md` / `index_strategy_analysis.md` are completed.

## Risk acceptance
Any accepted risk must be documented with owner, rationale, and review date. Trading-behavior risks
require explicit approval.
