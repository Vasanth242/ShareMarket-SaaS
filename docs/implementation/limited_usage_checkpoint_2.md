# Limited-Usage Checkpoint 2 — Essential Local Work

## Implemented in this session

1. **Test isolation guard**
   - `backend/apps/core/tests/phase12_base.py`
   - Restores test catalogue availability before subscriptions/instances.
   - No assertions weakened; no skip added.

2. **Kite market-data adapter**
   - `backend/apps/marketdata/providers/kite.py`
   - REST instruments/quotes/candles, ticker subscriptions, reconnect/backoff,
     subscription restoration, freshness/health, duplicate/stale tick rejection.
   - `backend/apps/marketdata/tests/test_kite.py` uses fakes only.
   - Real `kiteconnect` path remains unverified/blocked.

3. **ST outbox mapping**
   - `backend/apps/integration/st_telemetry_ingest.py`
   - Optional `ST_NOTIFICATIONS_ENABLED` mapping with event dedupe.
   - `backend/apps/integration/tests/test_st_notifications.py`.

4. **Snapshot ledger materialization**
   - `backend/apps/integration/services.py`
   - Materializes external orders, execution events, reconciliation runs/issues
     and critical risk events for unprotected positions.
   - `backend/apps/integration/tests/test_ingest.py`.

5. **Frontend**
   - `frontend/src/features/risk/RiskPage.tsx`
   - `frontend/src/features/admin/AdminUsersPage.tsx`
   - `frontend/src/features/admin/AdminRolesPage.tsx`
   - `frontend/src/services/admin.ts`, risk service update, routes/nav.

6. **Safety/deployment**
   - `INDEX_AVG_MANAGED_BY_SYSTEMD` blocks Django Popen in staged mode.
   - Systemd control units use module invocation; PAPER paths moved to `/opt/index-avg`.
   - Notification unit uses a protected env file.
   - `.env.example` documents new names.

## Not implemented — intentionally

- Real Kite login/session/callback/refresh.
- Real or mock Zerodha order placement/modify/cancel.
- Unified background scheduler.
- Full ST telemetry → ExecutionEvent linkage.
- Platform settings/monitoring/live orders UI.
- Linux process/recovery tests.
- Any VPS/deployment change.

## Why no broker order code was added

Enabling order capabilities before an approved token/session flow, transport,
capability flag and LIVE authorization would create an unsafe trading path. The
existing broker abstraction deliberately keeps order capabilities disabled. A
mock-only transport should be the next isolated change, not a live shortcut.

## Files changed

See `git status` in Checkpoint 4 and `docs/implementation/phase_b_market_data_broker.md`.
