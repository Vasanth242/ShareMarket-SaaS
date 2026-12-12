# Index-avg parity matrix

## Critical finding

The current workspace PAPER implementation in `Index-avg/paper_service/` was built around `Index-avg/ignite_zerodha.py`, which is a **different** NIFTY strike/reference strategy. The actual `D:\Projects\Index-avg` entry point is `main.py` + `papertrader/` (multi-index Supertrend PAPER).

Therefore the current runner does **not** implement the actual Index-avg strategy. The existing generic feed/Django/notification foundations can be reused, but the strategy adapter must be replaced or extended. This is a BLOCKER for claiming Index-avg parity.

| Behavior | Original implementation | Current PAPER implementation | Status |
|---|---|---|---|
| Entry decision | Supertrend setup + later candle break (`engine.py:134-168`, `:186-209`) | Old `ignite_zerodha.py` reference-level opening/cross signal in `paper_service/runner.py` | MISMATCH |
| Instrument selection | Spot index by enabled config; option contract nearest expiry/strike (`engine.py:73-92`) | Old NIFTY strike rounding/reference strategy; no multi-index config | MISMATCH |
| Entry quantity | `lots_per_trade * option lot_size` (`engine.py:249-253`) | Old strategy lot sizing/quantity path | MISMATCH |
| Entry timing | Confirmation candle close, cutoff, fresh post-confirmation ask (`engine.py:220-239`) | Old strategy's entry window/tick reference | MISMATCH |
| Entry execution | Simulated best ask; no order call (`engine.py:240-266`) | PaperBroker all-or-none entry at ask/limit | DIFFERENT EXECUTION; not strategy parity |
| Initial SL | Exact same-interval option candle low (`engine.py:94-102`, `:240-266`) | Old strategy's stop-percentage/tick logic | MISMATCH |
| Target 1 | Not implemented in actual Index-avg | Old strategy has T1/trailing ladder | NOT APPLICABLE / MISMATCH |
| Target 2/3 | Not implemented in actual Index-avg | Not implemented | NOT IMPLEMENTED BY ORIGINAL |
| Partial exit | Not implemented in actual Index-avg (`engine.py` has no partial exit) | PaperBroker supports partial SL fills and halt; not a strategy partial exit | MISMATCH / DO NOT ADD |
| Trailing activation | Entry + `trail_activation_points`; SL to entry (`engine.py:293-299`) | Old strategy's T1/trailing ladder | MISMATCH |
| Trailing update | `max(entry, highest - trail_distance_points)`, monotonic (`engine.py:300-306`) | Old strategy trailing steps | MISMATCH |
| SL exit | Best bid <= active SL; exit at bid (`engine.py:309-311`, `:338-361`) | PaperBroker SL-LIMIT simulation using trigger/limit | MISMATCH |
| Supertrend reversal exit | Completed spot bar opposite direction → pending fresh-bid exit (`engine.py:270-275`, `:313-320`) | No Supertrend engine | NOT IMPLEMENTED |
| Forced time exit | Config `forced_exit_time_ist`, wait for fresh bid (`engine.py:363-364`) | Old runner hardcoded 15:35 semantics / different path | MISMATCH |
| Position monitoring | Option bid quote management + spot bar reversal (`engine.py:277-311`) | Old runner paper broker/monitor | MISMATCH |
| Multiple indices | Independent engines for NIFTY/BANKNIFTY/SENSEX (`main.py:95-111`) | Single Index plugin path | NOT IMPLEMENTED |
| Restart/recovery | SQLite `Store` restores one PENDING setup and one OPEN position; multiple open trades pause (`engine.py:104-132`) | Day/reference/contracts meta only; no active position/trade journal | MISMATCH / INCOMPLETE |
| State persistence | `papertrader/store.py` signals/trades/events SQLite | PaperStore orders/halt/day meta; Django paper models separate | MISMATCH / PARTIAL |
| Telegram | Direct `papertrader/notify.py` HTTP | No original engine integration; ShareMarket outbox exists | MISMATCH |
| Feed lifecycle | KiteTicker plus 5-minute candle assembly, reconnect/history refresh (`main.py:122-247`) | Generic feed socket + 5-minute? Current runner feeds ticks but no Supertrend/candle engine | NOT IMPLEMENTED |
| No real order calls | Confirmed no place/modify/cancel in original source | `PaperKiteShim` raises on order operations | MATCH ON ISOLATION; not strategy |
| PAPER safety | `trading_mode=PAPER`, `allow_live_orders=false` (`main.py:29-35`) | Runner has no live broker client | MATCH ON SAFETY INTENT |
| Django separation | No ShareMarket integration in original | Separate IndexPaper tables/APIs | FOUNDATION ONLY |

## Required implementation decision

To achieve real parity, the integration must use `papertrader.engine.IndexEngine` and its Supertrend/multi-index behavior, not `ignite_zerodha.py`. The existing `paper_service` should be marked legacy/unrelated or replaced by an adapter for the actual package.

## Actual external-engine adapter status

A new adapter now exists at `Index-avg/original_plugin/` and imports the external `papertrader.IndexEngine` without modifying it.

| Behavior | Adapter status | Evidence |
|---|---|---|
| Setup/entry contract selection | MATCH (delegates `IndexEngine._mark_setup`/`_option_contract`) | `original_plugin/tests/test_engine_parity.py` passes |
| Entry quantity/entry price/initial SL | MATCH (delegates `IndexEngine._enter`) | parity test passes |
| SL exit decision | MATCH (delegates `manage_option_quote`/`_close_position`) | parity test passes |
| Trailing activation/update | MATCH by delegation; parity test covers activation/SL comparison | `test_engine_parity.py` |
| Supertrend reversal | MATCH by delegation; parity test covers reversal request | `test_engine_parity.py` |
| Forced time exit | MATCH by delegation; parity test covers forced request | `test_engine_parity.py` |
| Multi-index setup | ADAPTER LOOPS, not yet tested with multiple indices | source inspection |
| Recovery | Original `Store`/`restore_state` is used; open-position/restart test pending | source inspection |
| Feed/candle assembly | Adapter reimplements the main-loop orchestration; not proven against original main over a full session | source inspection |
| Telegram | Direct sender replaced by NullTelegram; ShareMarket outbox mapping not yet wired | adapter source |
| Django telemetry | Adapter JSONL schema is ingested into separate paper models in a focused integration test; full runner→ingest session pending | `backend/apps/index_paper/tests/test_original_telemetry.py` |
| No real order calls | Original source scan passes; no Kite order client constructed by adapter | adapter test |

The new adapter is not yet operational evidence. It is a source-faithful strategy adapter plus unit/parity tests, not a validated full market-session runner.
