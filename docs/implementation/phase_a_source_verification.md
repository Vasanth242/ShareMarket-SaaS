# Phase A — Original Strategy Source Verification

Date: 2026-12-19
Scope: read-only source inspection. No original strategy file was modified.

## 1. Source locations

| Strategy | Path | Availability |
|---|---|---|
| ST Daily Touch | `D:\Projects\ShareMarket-SaaS\STdailytouchzerodha` | PRESENT |
| Index-avg original | `D:\Projects\Index-avg` | PRESENT |
| Index-avg adapter | `D:\Projects\ShareMarket-SaaS\Index-avg\original_plugin` | PRESENT |

The VPS does **not** contain the Index-avg source; this document concerns the
local source only.

## 2. Source hashes

SHA-256, measured locally:

```text
D2F1BE4570136E062F98D34744C2EA253004D1732190177D5E45539BAFAEFBF1  D:\Projects\Index-avg\main.py
4B4A182322664B19574D0005E05E54EF8EAA1853EDC19F12EDDCB4AD6BFEBC3D  D:\Projects\Index-avg\papertrader\engine.py
50566BB7B0DB24F781DB127D071A5799CE9220D98F5559957380C78124EBAF2F  D:\Projects\Index-avg\papertrader\store.py
52950CEF16A7F6001E0AD4CB7345B69983C81516789C12E62BA81964AB6CC1D7  STdailytouchzerodha\scanner_FNO_reclaim_live-1min.py
19325BE5970BFB1DAABBA52A6E531E7020DCA70B42D6C25EF45B4D659FFD2178  STdailytouchzerodha\order_manager.py
```

ST Git HEAD:

```text
77f0e910a47c457efe043c8ceeeaa8fc59195e65
```

The ST working tree contains staged test/taste additions and untracked runtime
files. The source hashes above are the current local values, not a claim that ST
is byte-identical to its original upstream commit. Index-avg is imported through
the adapter loader and is not copied into the main repository.

## 3. Index-avg original behavior

Source: `main.py` and `papertrader/engine.py`.

Verified behavior:

- Supertrend period/multiplier from config; 5-minute spot candles.
- Setup: bullish touch / bearish touch relative to Supertrend.
- Entry: later candle close beyond marked high/low, with fresh option ask.
- Initial SL: same-interval option candle low.
- Quantity: `lots_per_trade × lot_size`.
- Position management: trailing activation at `entry + trail_activation_points`,
  trailing SL at `highest - trail_distance_points`, best-bid exits.
- Exit paths: initial option SL, trailing SL, Supertrend reversal pending exit,
  forced time exit, and manual operator close.
- Persistence: original `papertrader.Store` for signals/trades/events.
- No order-placement calls in `main.py` or `papertrader/engine.py`.
- The original engine has **no Target 1/Target 2 partial-exit model** in
  `papertrader/engine.py`; the adapter must not invent one.

## 4. Index-avg adapter comparison

Adapter: `Index-avg/original_plugin/`.

| Original behavior | Adapter treatment | Status |
|---|---|---|
| Load `papertrader.IndexEngine` | `loader.py` imports from `INDEX_AVG_SOURCE_DIR` | MATCH |
| Supertrend setup/entry/SL | delegated; no override of decision methods | MATCH |
| Trailing/reversal/forced exit | delegated; telemetry hooks only | MATCH |
| Manual close | calls original `_close_position` | MATCH |
| Store ledger | uses original `Store` | MATCH |
| Multiple open trades | original `RECOVERY_ERROR`; adapter blocks further actions | MATCH + fail-closed wrapper |
| Targets/partials | not present in original | NOT APPLICABLE |
| Telegram | original `Telegram` replaced by `NullTelegram`; notifications come from ShareMarket | INTENTIONAL BOUNDARY |
| Kite market data | feed facade only; no order client/credentials | INTENTIONAL BOUNDARY |

Parity tests cover setup, entry quantity/price, initial/trailing SL, reversal,
forced exit, manual close, single open-position restore, two-index restore and
multiple-open-trade reconciliation. Full live-market parity is not tested.

## 5. ST original behavior and integration boundary

ST is not reimplemented. Its original files remain authoritative:

- `scanner_FNO_reclaim_live-1min.py` owns watchlist, reclaim, breakout, targets,
  partial exits, stop-loss movement, EOD exits and live order decisions.
- `order_manager.py` owns Zerodha order placement, SL-LIMIT handling, duplicate
  prevention, recovery and broker reconciliation.
- `market_scheduler/market_session_controller.py` owns the 09:15–15:20 session
  start/stop authority.
- ShareMarket receives additive telemetry and read-only ST snapshots. It does
  not place ST orders and does not start a second ST process.

The local ST files have additive telemetry hooks from a prior phase. That is a
source-preservation discrepancy: ST is not byte-for-byte untouched. No further
strategy changes were made in this phase.

## 6. Missing source dependencies

- `D:\Projects\Index-avg` is external to the main repository. A clean main-repo
  checkout does not contain it and cannot run original-adapter tests; the
  backend test now skips when absent.
- A normalized production `config.json` for the external Index-avg source is not
  present. Only deterministic test configs exist.
- `kiteconnect`, market-data credentials and a Linux feed service are not
  present in the SaaS backend. Real feed validation remains BLOCKED.
- ST is a nested repository; clean main-repo CI does not include its source.

## 7. Source verification conclusion

**PASS for local source availability and adapter parity scope.**
**BLOCKED for clean-clone reproducibility and real Linux market data.**
No original strategy algorithm was rewritten. The absence of Target/partial
logic in Index-avg is intentional and must not be “fixed” by inventing new
strategy behavior.

## 8. Required next inputs

1. A decision on how the nested Index-avg source is packaged for clean CI and
   deployment (git submodule, release artifact, or approved install path).
2. An approved sanitized Index-avg production `config.json`.
3. A Linux market-data credential set and an approved feed deployment window.
4. A decision on whether ST additive telemetry hooks are accepted as the
   production source baseline or must be reverted to a separately reviewed
   telemetry adapter.
