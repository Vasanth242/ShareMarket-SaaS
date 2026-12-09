# Paper Execution Model — Limitations

Phase: 10 (documentation of Phase 8/9 behaviour; not a model change)

## Current model

`apps.execution.services` supports three explicit fill models:

| Model | Behaviour |
|---|---|
| `immediate_full` (used by ST) | Entire quantity fills immediately at the strategy-supplied price |
| `partial` | A caller-supplied quantity fills; remainder stays `PARTIALLY_FILLED` |
| `no_fill` | Order rests as `OPEN` and never fills automatically |

The ST plugin uses `immediate_full` for entries, partial exits and final exits. Exit prices are the
strategy's stop/target/candle-close values; entry prices are the signal candle close (or reclaim
level for breakout entries).

## What the model does **not** simulate

- **No bid/ask spread** — fills occur at a single price, not at the touch or through the book.
- **No slippage** — marketable stops and EOD exits fill exactly at the trigger/close.
- **No gap risk** — a stop is assumed to fill at the stop even if price gaps through it.
- **No liquidity/queue** — unlimited size fills instantly; no partial fills from depth.
- **No latency** — signal detection, risk approval and fill are same-instant.
- **No fees, taxes, STT, exchange charges or brokerage** — no P&L ledger.
- **No margin engine** — sizing uses a configured budget × assumed leverage, not broker margins.
- **No resting broker SL-LIMIT** — the original strategy's broker-side protection order,
  SL-M→SL-LIMIT migration, protection verification and ambiguous-exit reconciliation are not
  reproduced. The strategy-level SL/target sequencing is preserved inside the engine.
- **No broker reconciliation** — no comparison against real order/trade books.
- **Partial fills for ST** — the ST engine never requests `partial`; its "partial exit" is a full
  fill of a reduced quantity (50% of entry), which is behaviourally different from a partial fill
  of a single order.

## Consequences for interpreting results

Paper results demonstrate **strategy rule sequencing and platform plumbing**, not achievable real
P&L. A stop-loss exit at the stop price is optimistic in fast/gapping markets. EOD exits at the
trigger candle close are also optimistic. Do not present paper results as real trading performance.

## Future work (not implemented)

- Slippage/spread models per instrument class.
- Depth-aware partial fills and queue position.
- Fee/tax schedule and a realized P&L ledger.
- Gap-aware stop handling (fill at next available price).
- Broker-side protective orders and reconciliation in a later live phase.
