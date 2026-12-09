# Strategy Comparison

> Supersedes the Phase 1 placeholder `strategy_logic_comparison.md`.

| Dimension | STdailytouchzerodha | Index-avg |
|---|---|---|
| Philosophy | Intraday **equity momentum reclaim/breakout** around a fixed daily Supertrend | Intraday **directional index-option** momentum above/below a prior-day option-range midpoint |
| Universe | F&O stock universe (≈180–220 equities) | NIFTY 50 options: one CE + one PE at one strike (nearest expiry) |
| Instrument selection | F&O ∩ NSE EQ, token map | Prev-session spot close → strike rounded up to 50; nearest expiry; require prior-session candles else skip day |
| Reference/trigger | Previous completed **daily Supertrend (10, 3.0)** | Midpoint of prior-day CE/PE high/low ranges |
| Timeframes | Daily (ST), 5-min (touch/reclaim), 1-min (breakout/exits) | Daily (setup) + WebSocket ticks (signals) |
| Indicators/filters | Body%, range%, close-location, volume factor; Supertrend | Reference cross, ask-cap, simultaneous-signal skip; fixed points |
| Entry logic | Fast-recovery / reclaim (± immediate) / close-confirmed 1-min breakout | Opening or upward cross above reference per side; ask ≤ reference×1.05 |
| Entry order | MARKET (MIS) | LIMIT at ask (reprice up to 3×, 8s timeout) |
| Stop-loss | Candle-extreme ±0.25%, capped at 1.20% risk | Entry − 25 points per contract |
| Targets | T1 +1% (50% book) → SL to cost; T2 +2%; EOD 15:10 | T1 +25 pts (SL to entry); trail from +45 pts (+20 steps); forced 15:35 |
| Trailing | No price-trailing; fixed % targets + cost SL | Explicit trailing SL ladder |
| Position sizing | Broker MIS **margin** (₹10k budget, even qty), fail-closed | `lot_size × 1` (fixed 1 lot) |
| Order types | MARKET entry/exit, persistent SL-LIMIT, modify | LIMIT buy, SL-LIMIT sell, MARKET exits, modify |
| Broker surface | orders, positions, margins, instruments, historical | orders/history, positions? (no), quote, ltp, instruments, historical, websocket |
| Scheduling | 5-min master + 5-s fast scan; EOD 15:10; shutdown 15:20 | Tick-driven; forced exit 15:35 |
| State | JSON + SQLite daily lock + broker duplicate file; restart recovery | In-memory only; no recovery |
| Duplicate prevention | Tool-owned state, daily SQLite lock, broker duplicate check, TGT1 one-shot, ambiguous-exit gating | In-memory flags only; no persistent lock |
| Notifications | Telegram (rich) | Telegram (async) |
| Config source | `config.py` + env + `trading_config.py` | Env (`.env`) |
| OS affinity | Linux-heavy (snap Chromium, systemd, /tmp) with partial Windows lock support | Portable |
| Integration complexity | **High** (state machine, order lifecycle, recovery, browser login, margin sizing) | **Medium** (single-file, websocket, but no persistence/recovery) |
| Key failure points | Browser/TOTP login, IP whitelist, SL protection verification, ambiguous exits, SQLite lock correctness, backtest/live divergence | Websocket drop, missing prior-session candles, no crash recovery, stale access token, fixed-point SL on premium |

## Shared vs strategy-specific
**Shareable platform components:** authenticated/session management, instrument master & market
data, broker order abstraction, order/trade/position models, execution orchestration, risk gate,
entitlement checks, notifications, audit, scheduler/supervisor, per-instance state isolation.

**Must remain strategy-specific:** signal rules, indicator math (Supertrend vs reference/ask logic),
SL/target/trailing formulas, sizing models, session windows, recovery expectations, and the
duplicate-prevention semantics.

**Do not force one design:** their state models and order lifecycles differ substantially. A common
plugin contract with strategy-specific config schemas and execution intents is appropriate; a single
shared signal/sizing implementation is not.
