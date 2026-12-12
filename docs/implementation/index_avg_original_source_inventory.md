# Index-avg original source inventory

Source inspected: `D:\Projects\Index-avg` on 12 December 2026.
The original folder was treated as read-only. Token/PDF/binary files were not read.

## File inventory

| File | Purpose |
|---|---|
| `main.py` | Actual entry point. Loads config, validates PAPER safety, downloads instrument master, restores engines, connects KiteTicker, assembles 5-minute spot candles, dispatches option quotes, runs forced-exit checks. |
| `papertrader/engine.py` | Per-index strategy engine: contract selection, Supertrend setups, entries, SL, trailing, exits, SQLite persistence hooks. No order calls. |
| `papertrader/store.py` | SQLite `signals`, `trades`, `events` tables; additive migrations; pending/open recovery queries. |
| `papertrader/indicators.py` | Supertrend/ATR implementation. |
| `papertrader/notify.py` | Direct Telegram HTTP sender; no retry/outbox/dedupe. |
| `auth.py` | One-time Kite login/token generation; writes `data/access_token.json`. |
| `export_trades.py` | CSV export from `data/trading.db`. |
| `performance_report.py` | Closed-trade/performance summary. |
| `requirements.txt` | `kiteconnect>=5.0.1`, `pandas>=2.0.0`, `requests>=2.31.0`, `pytz>=2024.1`. |
| `README.md` | Architecture, strategy rules, limitations, run instructions. |
| `README_INSTALL.txt` | File replacement/install notes and safety limitations. |
| `run_auth.bat`, `run_paper_trading.bat` | Windows launch helpers. |
| `test_options_depth.py`, `test_telegram.py`, `test_three_indices.py`, `test_zerodha_auth.py`, `test_zerodha_websocket.py` | Ad-hoc connectivity/probe scripts, not a formal test suite. |
| `.gitignore` | Ignores `config.json`, `data/`, `logs/`, `__pycache__`, `.venv`. |
| `kite_access_token.txt` | **Credential file. Not read. Must never be integrated or committed.** |
| `api info.txt` | Small local note; not read because it may contain credentials. |
| `papertrader/ethik ka11.pdf` | Unrelated binary document; not read. |
| `ignite_zerodha.py` | A separate 928-line NIFTY strike/reference strategy. **Not imported by `main.py`.** Legacy/unrelated to the actual multi-index PAPER trader. |
| `config.json` | **Absent locally** (gitignored). Required at runtime for indices/strategy/credentials. |
| `data/trading.db` | Runtime SQLite database; absent locally. |
| `data/access_token.json` | Runtime credential; absent locally. |
| `logs/papertrader.log` | Runtime log; absent locally. |

## Entry point and lifecycle

Entry point: `main.py:main()` (`main.py:56`).

1. `load_config()` reads `config.json` from CWD (`main.py:19-27`).
2. `validate_paper_safety()` requires `trading_mode == "PAPER"` and `allow_live_orders is False` (`main.py:29-35`).
3. Reads `data/access_token.json` and constructs `KiteConnect` / `KiteTicker` (`main.py:77-110`).
4. Downloads instrument master; creates `Store(runtime.database_file)` and `Telegram` (`main.py:82-94`).
5. Builds one `IndexEngine` per enabled index (`main.py:95-111`).
6. Connects KiteTicker with callbacks that enqueue control events/ticks (`main.py:122-134`).
7. Main loop owns candle assembly, option quote dispatch and forced-exit checks (`main.py:148-247`).
8. On disconnect, clears partial candles/subscriptions, marks feeds unhealthy, pauses entries (`main.py:165-178`).
9. On reconnect, refreshes history, resets first partial bucket, resubscribes, resumes (`main.py:148-164`).
10. Ctrl+C leaves open paper positions in SQLite; does not flatten (`main.py:240-247`).

## Strategy components (`papertrader/engine.py`)

| Component | Location |
|---|---|
| Contract selection by nearest expiry/strike | `IndexEngine._option_contract` (`:73`) |
| Same-interval option candle low / initial SL | `_option_candle_low` (`:94`) |
| Restore pending setup/open trade | `restore_state` (`:104`) |
| Completed-bar setup/entry/cancel logic | `process_bar` (`:134`) |
| Mark setup | `_mark_setup` (`:186`) |
| Simulated entry at best ask | `_enter` (`:220`) |
| Spot Supertrend reversal exit request | `_manage_spot_bar` (`:270`) |
| Option bid quote management, trailing, SL exit | `manage_option_quote` (`:277`) |
| Pending exit requiring fresh bid | `_request_exit` (`:313`) |
| Persist open trade | `_save_trade` (`:322`) |
| Close trade at bid | `_close_position` (`:338`) |
| Forced time exit check | `forced_exit_check` (`:363`) |

## Data dependencies

- Kite instrument master (`kite.instruments()`).
- Kite 5-minute spot history (`kite.historical_data`).
- Kite option 5-minute candle low for initial SL (`engine.py:96`).
- KiteTicker spot/option ticks (`main.py`).
- `pandas` DataFrames for instruments/candles.
- SQLite `data/trading.db`.
- `config.json` (gitignored; absent locally).
- Kite access token in `data/access_token.json` (credential; not read).
- Telegram bot token/chat in config for `papertrader/notify.py` (credential; not read).

## Order-path audit

Searches of `main.py`, `papertrader/engine.py`, `store.py`, `indicators.py`, `notify.py` found **no** `place_order`, `modify_order`, or `cancel_order` calls. The engine is already PAPER-only and simulates entry at ask and exit at bid.

The Kite surfaces used are:
- `KiteConnect.instruments`
- `KiteConnect.historical_data`
- `KiteTicker` subscribe/mode/connect callbacks
- `auth.py` session generation only

This does **not** prove the token lacks order capability; it only proves the audited source does not call order methods.

## Telegram

`papertrader/notify.py` posts directly to Telegram if configured. It has no retry, dedupe, delivery ledger or uncertainty state. The original engine calls `self.telegram.send(...)` from `_send()`.

## Persistence/recovery

- SQLite `signals`, `trades`, `events`.
- `restore_state` loads the last PENDING signal and one OPEN trade per index.
- Multiple OPEN trades for one index pauses recovery (`engine.py:119-123`).
- Pending setup is restored only if its option token is present in the current instrument master.
- Open position JSON is restored; engine waits for fresh quotes; no order is placed.
- README states recovery is incomplete/requires manual review; the engine sets an open position but the surrounding process must supply quotes and candle state.

## Threads/timers/WebSocket

- KiteTicker callbacks enqueue events/ticks; main thread owns engine/SQLite state (`main.py:122-134`).
- No custom thread pool.
- Main loop handles control events and tick dispatch.
- WebSocket reconnect is delegated to KiteTicker (`reconnect=True`, `main.py:122`).
- No scheduled timer beyond the loop’s forced-exit checks.

## Integration risks

1. **Wrong source was previously used by the workspace PAPER runner.** `Index-avg/paper_service` is built around `ignite_zerodha.py`, a different strategy. The actual `D:\Projects\Index-avg` entry is `main.py` + `papertrader` Supertrend logic. They must not be conflated.
2. `config.json` is absent; runtime config must be supplied without committing credentials.
3. `kite_access_token.txt` / `data/access_token.json` must never be copied into ShareMarket or logs.
4. `pandas` is required but absent from the current backend venv.
5. The original supports multiple indices (NIFTY/BANKNIFTY/SENSEX); ShareMarket currently has a single Index Paper monitor/plugin concept.
6. Original Telegram is direct HTTP; it must be suppressed and replaced by the ShareMarket outbox.
7. Original engine's `kite` argument is used for historical data; a feed adapter must provide equivalent data without exposing order capability.
8. Original `Store` is a second SQLite execution ledger. ShareMarket ingestion must not duplicate or silently diverge from it.
9. Original has no partial exits/T2/T3; do not add them.
10. Forced exit time is configuration-driven; README warns about the 15:30 session close and uses 15:25 default.
11. Recovery is limited; multiple open trades pause, and pending setups may be invalidated by a changing instrument master.
12. The PDF and credential/note files are unrelated to runtime integration.
