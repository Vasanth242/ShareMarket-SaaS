# Index-ST replacement migration

Status: **LOCAL RELEASE CANDIDATE / NOT DEPLOYED**
Date: 2026-12-20

> **V3.4 update:** the authoritative standalone runtime is now
> `Index-ST/V34_Server/`. ShareMarket's V3.4 read-only journal adapter,
> ingestion command, API and plugin metadata are documented in
> [index_st_v34_monitoring.md](./index_st_v34_monitoring.md). This older
> document remains for the original adapter history and platform boundaries.

## Architecture

- **Index-ST PAPER** is the replacement strategy, registered as plugin
  `index-st-paper`.
- The authoritative runtime source is vendored under
  `backend/apps/strategy_index_st/runtime_source/`. Only integration seams were
  changed: relative imports, configurable config path, durable telemetry export
  and error/telemetry event labels. Strategy decisions are unchanged.
- The runtime is a separate process with its own service identity and SQLite
  database. Django never imports or starts the Kite WebSocket.
- **ST Daily Touch LIVE** remains in its existing service, order manager and
  session lifecycle. ShareMarket only ingests its telemetry.
- Notifications use the existing `NotificationEvent`/`NotificationOutbox`/
  notification API. No second notification system was added.

## Event flow

```text
Index-ST decision
  -> SQLite events row (durable source of truth)
  -> append-only JSONL export (fsync; exported flag set after append)
  -> index-st-telemetry-ingest.timer
  -> IndexSTEvent / IndexSTIngestionState / IndexSTQuarantine
  -> enqueue_notification(strategy_slug=index-st-paper, trading_mode=PAPER)
  -> authenticated notification API
  -> website notification centre
```

Each record carries a UUID `event_id`. Re-export after a crash is safe because
ingestion deduplicates by `event_id`. Malformed lines are quarantined and the
byte offset advances. An incomplete tail is left for the next run.

## Event mapping

| Index-ST source | Notification type | Severity |
|---|---|---|
| `SIGNAL` | `index_st.signal` | INFO |
| `BREAKOUT_TRIGGER` | `index_st.breakout` | INFO |
| `ENTRY` | `index_st.entry` | SUCCESS |
| `TARGET_1` | `index_st.target_1` | SUCCESS |
| `TARGET_2` | `index_st.target_2` | SUCCESS |
| `TARGET_3` | `index_st.target_3` | SUCCESS |
| `PARTIAL_EXIT` | `index_st.partial_exit` | INFO |
| `EXIT_PENDING` | `index_st.exit_pending` | WARN |
| `TRADE_CLOSED` / `EXIT` | `index_st.trade_closed` | SUCCESS |
| `RECOVERY_WARNING` | `index_st.recovery_warning` | WARN |
| `RECOVERY_ERROR` | `index_st.recovery_error` | ERROR |
| `MARKET_DATA_ERROR` / `SIGNAL_ERROR` | `index_st.market_data_error` | ERROR |
| `SERVICE_FAILURE` | `index_st.strategy_service_failure` | ERROR |
| `CANCELLED` | `index_st.setup_cancelled` | WARN |

Stop adjustment is carried by the T1/T2 event bodies (`stop moved to ...`),
matching the source event names; no field is fabricated.

## Ownership

- `INDEX_ST_OWNER_EMAIL` must resolve to a ShareMarket user when
  `INDEX_ST_NOTIFICATIONS_ENABLED=true`; otherwise ingestion fails closed.
- `ST_OWNER_EMAIL` is used for ST notifications; if missing, ST notifications
  are not broadcast. Existing global integration events are unchanged.
- Notification API list/read endpoints remain scoped to the authenticated owner.

## Legacy Index-avg cleanup

- `LEGACY_INDEX_AVG_ENABLED` defaults to **false** in base/staging settings.
  The old `index-avg` and `index-avg-paper` plugin registration is skipped.
- Migration `strategy_index_st.0002_seed_strategy` creates `index-st-paper` and
  marks `index-avg`/`index-avg-paper` unavailable in the catalogue.
- Old Django apps, models and migrations remain for historical records and
  rollback. Their source directories and old JSONL spool are not deleted.
- Frontend routes/navigation no longer expose the old Index-avg pages.
- Test settings set `LEGACY_INDEX_AVG_ENABLED=true` so historical regression
  tests continue to run.

## Deployment outline (approval required)

1. Back up the staging database and ST database.
2. Create `index-st` OS user/group and `/var/lib/index-st/{data,logs,telemetry}`.
3. Install the isolated runtime package at `/opt/index-st/backend`; this is the
   service `WorkingDirectory` and `PYTHONPATH`. Copy only the runtime package
   (`apps/__init__.py` and `apps/strategy_index_st/`); never copy Django `.env`.
4. Install a separate runtime venv at `/opt/index-st/.venv` with
   `backend/requirements-index-st.txt`.
5. Place the config at `/etc/index-st/config.json` (`0640 root:index-st`) and the
   ST-owned token snapshot at `/etc/index-st/access_token.json`
   (`0440 root:index-st`; never copy the ST live file).
6. Install `index-st.service` and `index-st-telemetry-ingest.{service,timer}`.
   The runtime unit uses `ProtectHome=true`, `ProtectSystem=strict`,
   `UMask=0027`, read-only `/etc/index-st`, and writable
   `/var/lib/index-st` only. The ingestion unit writes only the Django data
   directory `/home/trader/sharemarket-staging/data` and
   `/var/lib/index-st/telemetry`; it must not write to
   `/home/trader/sharemarket-staging/backend/data`.
7. Confirm the `index-st` identity cannot traverse `/home/trader` or read the
   Django `.env`; the runtime must only read `/opt/index-st`, `/etc/index-st`
   and write `/var/lib/index-st`. The ingestion service runs as the existing
   Django identity (`trader`) and reads the approved telemetry path.
8. Apply additive migrations on a database copy first:
   `notifications.0004...`, `strategy_index_st.0001`, `strategy_index_st.0002`.
9. Set `INDEX_ST_OWNER_EMAIL` and `ST_OWNER_EMAIL`; leave
   `TELEGRAM_NOTIFICATIONS_ENABLED=false`.
10. Start the PAPER runtime and telemetry timer during a market session, verify
    new notifications, then remove the old Index-avg units only after approval.

## Rollback

1. Stop and disable `index-st.service` and `index-st-telemetry-ingest.timer`.
2. Leave the Index-ST SQLite database and JSONL spool intact for audit.
3. Set `INDEX_ST_ENABLED=false` and `INDEX_ST_NOTIFICATIONS_ENABLED=false`.
4. Restore the prior Django release/commit and prior `.env`.
5. Restore the database backup if migrations must be reversed. Do not edit ST
   trades, ST database or ST order manager.
6. Re-enable `LEGACY_INDEX_AVG_ENABLED=true` only if the prior Index-avg
   deployment must be restored.
7. Verify `sharemarket.service`, `st-trader.service` and all ST timers remain
   healthy; do not restart ST unless its own lifecycle requires it.

## Safety verification

- No order-placement, modification or cancellation calls exist in the vendored
  runtime (AST test).
- The runtime validates `trading_mode == "PAPER"` and
  `allow_live_orders is False` before reading credentials or connecting.
- No separate notification database/API was added.
- Telegram remains disabled by default.
- Only integration seams differ from `D:\Projects\Index-ST`: relative imports,
  config path, error labels, and the telemetry sink. `indicators.py` and
  `notify.py` are byte-identical; `engine.py` differs only in the final close
  event label (`TARGET_3` vs `TRADE_CLOSED`).

## Local verification (2026-12-20)

- Backend suite: **676 tests OK**.
- Migration drift: **no changes detected**.
- Frontend: **typecheck exit 0**, **production build exit 0**.
- Strategy tests: PAPER checks, stale-tick rejection, 2-lot entry, T1 partial,
  T2 stop move, T3 close, telemetry durability/retry.
- Notification tests: ownership, duplicate rejection, strategy/mode filters,
  pagination, unread count, read authorization.
- Legacy regression: 53 StrategyIndex tests still pass under the test-only
  legacy flag.

## Not verified / blockers

- No real KiteTicker session has been run with the vendored runtime.
- `kiteconnect` is not installed in the Django venv; the separate runtime venv
  and dependencies must be installed on the VPS.
- No VPS installation, service restart, database migration or Telegram delivery
  was performed.
- ST process identity remains shared with Django (`trader`); the token snapshot
  design is unchanged and still requires the approved security work.
- Old Index-avg Django apps/models/migrations remain for historical data and
  rollback; they are not registered or exposed when `LEGACY_INDEX_AVG_ENABLED`
  is false.
- A production backup/restore test is still required before migration.
- `systemd-analyze verify` was not available on the Windows workstation (no
  WSL or container runtime); the unit files passed an INI/directive path and
  sandbox assertion check, but Linux `systemd-analyze verify` remains required
  before installation.

## Template correction verification

- `index-st.service` uses `WorkingDirectory=/opt/index-st/backend`,
  `PYTHONPATH=/opt/index-st/backend`, `ProtectHome=true`, and `UMask=0027`.
- The runtime identity reads only `/opt/index-st`, `/etc/index-st` and writes
  `/var/lib/index-st`; it cannot read the Django `.env`.
- `index-st-telemetry-ingest.service` writes only
  `/home/trader/sharemarket-staging/data` and `/var/lib/index-st/telemetry`;
  the incorrect `/home/trader/sharemarket-staging/backend/data` path was
  removed.
- Backend suite: **676 tests OK**; migration drift: **none**; frontend
  typecheck/build passed; `git diff --check` passed.
