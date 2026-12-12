# Index-avg PAPER integration architecture

## Source and strategy

- Original source: `D:\Projects\Index-avg` (read-only during integration).
- Actual entry point: `main.py` + `papertrader/IndexEngine`.
- `Index-avg/ignite_zerodha.py` is a legacy unrelated strategy and is not used by the new adapter.
- Adapter: `Index-avg/original_plugin/`.

## Components

```text
Kite market-data credentials
  -> paper_service.feed_service (KiteTicker/instruments/historical only)
      -> Unix socket feed
          -> original_plugin OriginalIndexPaperRunner
              -> papertrader.IndexEngine (original decisions)
              -> papertrader.Store (original signals/trades/events)
              -> original_plugin.TelemetryWriter (JSONL)
                  -> Django ingest_index_paper_telemetry
                      -> IndexPaper* tables
                      -> /api/v1/index-paper/
                      -> /live/index-monitor
```

## Boundaries

- The runner/adapter has no Kite credentials and constructs no `KiteConnect`/`KiteTicker`.
- The feed service is the only market-data credential holder.
- The original engine contains no order-placement calls; the adapter adds none.
- `papertrader.Telegram` is replaced with `NullTelegram`; no direct Telegram HTTP from the adapter.
- The legacy `paper_service.PaperBroker`/`PaperKiteShim` is not used by the actual Supertrend adapter. It remains only for the old strategy and must not be mistaken for the original Index-avg engine.
- Django tables are separate from ST LIVE tables.

## Runtime inputs

- `INDEX_AVG_SOURCE_DIR` — path to the read-only original folder.
- `INDEX_AVG_CONFIG` — sanitized config JSON containing `indices`, `strategy`, `runtime`; no Zerodha/Telegram secrets in the runner config.
- `INDEX_AVG_DB` — original `Store` SQLite path (`data/trading.db` by default).
- `INDEX_AVG_TELEMETRY` — JSONL spool path.
- `INDEX_PAPER_FEED_SOCKET` — local Unix feed socket.
- Feed process environment supplies `INDEX_PAPER_KITE_API_KEY`, `INDEX_PAPER_KITE_ACCESS_TOKEN`, `INDEX_PAPER_FEED_TOKENS`; these are **not** available to the runner.

## Startup/shutdown

1. Feed service starts KiteTicker and serves data/tick requests.
2. Adapter loads the original `IndexEngine` and `Store`.
3. For each enabled index, it binds the spot token, loads completed history, restores pending/open state, and syncs feed subscriptions.
4. Ticks are validated and assembled into 5-minute candles; completed bars call the original `process_bar`.
5. Option quotes call the original `manage_option_quote`; forced exits call `forced_exit_check`.
6. SIGINT/SIGTERM stops the feed loop and closes the original Store.
7. Open paper positions remain in the original Store; no live order or flatten is performed.

## Recovery

- Original `Store.restore_state` restores one PENDING setup and one OPEN trade per index.
- Multiple OPEN trades pause recovery and emit an error.
- A missing option contract prevents setup restoration; the DB record remains.
- This adapter has not yet passed a full open-position restart integration test.

## Plugin

- Django plugin id: `index-avg-paper`.
- Name: `Index-avg — PAPER Trading`.
- Registered in `apps.index_paper.apps.ready()`.
- Catalog strategy seeded by `index_paper/0002_seed_strategy.py`.
- Plugin health is `DEGRADED` until live feed/session validation is complete.

## Telemetry event mapping

- `ENGINE_EVENT`: strategy message/activity, no position mutation.
- `SIGNAL`: pending setup.
- `POSITION_SNAPSHOT`: current paper position fields.
- `TRADE_CLOSED`: closed trade and realized paper P&L.

## Remaining BLOCKED items

- Real KiteTicker/Unix socket session on Linux.
- Full dynamic option subscription validation.
- Full feed/candle parity against original `main.py`.
- Original engine → JSONL → Django ingestion → API → browser session.
- Open-position/restart recovery through the integrated stack.
- Manual operator paper close with audit API.
- Original Telegram → ShareMarket outbox mapping.
- Systemd installation, credentials, Unix permissions, capacity.
