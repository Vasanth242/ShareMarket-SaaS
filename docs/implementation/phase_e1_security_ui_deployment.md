# Phase E1.1–E1.3 — Security, Website Market Data and Deployment Prep

Date: 2026-12-19
Scope: local implementation and read-only VPS inspection. No VPS file,
permission, service, token, migration or deployment change was made.

## 1. Implemented changes

- Dedicated read-only market-data bridge:
  - `backend/apps/marketdata/service.py`
  - `backend/apps/marketdata/management/commands/run_marketdata_service.py`
  - `backend/apps/marketdata/live_views.py`
- Authenticated `GET /api/v1/marketdata/live/`.
- User-persisted market watchlist:
  - `backend/apps/marketdata/models.py`
  - `backend/apps/marketdata/watchlist_views.py`
  - `backend/apps/marketdata/migrations/0001_watchlist.py`
  - `GET/POST /api/v1/marketdata/watchlist/`
  - `DELETE /api/v1/marketdata/watchlist/<uuid>/`
- New market-data page at `/market`:
  - live quotes, LTP, bid/ask, timestamp
  - connected/disconnected/stale badge
  - source DEMO/LIVE badge
  - persisted watchlist add/remove
- Systemd template:
  - `ops/systemd/sharemarket-marketdata.service`
  - dedicated identity, read-only source, restricted state, no capabilities,
    memory/CPU/task limits, graceful SIGTERM.
- `MARKETDATA_STATE_FILE` setting and `.env.example` names.

## 2. Read-only VPS security findings

Verified names only, no values:

```text
ST environment: KITE_API_KEY, KITE_API_SECRET, KITE_DEV_EMAIL,
KITE_DEV_PASSWORD, ZERODHA_USER_ID, ZERODHA_PASSWORD, TOTP_SECRET,
TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
```

ST token path:

```text
/home/trader/STdailytouchzerodha/tokens/access_token.json
```

Observed permissions: `trader:trader 0644`, 99 bytes.

**Security finding:** the bearer token is world-readable, and `auth.py` writes it
with a non-atomic `json.dump` directly to the live path. ST can delete and rewrite
it during `get_kite()`/login. The token carries account order authority at Kite
even if the market-data code has no order methods.

ST systemd environment:

```text
ST_TELEMETRY_ENABLED=1
ST_TELEMETRY_DIR=/home/trader/sharemarket-staging/data/st-telemetry
```

The market-data service must not read the ST `.env` or live token file.

## 3. Token publication design

Recommended, operator-approved procedure:

1. ST remains the sole owner of authentication and token rotation.
2. After a successful ST token refresh, publish a **snapshot**:
   `/etc/sharemarket/marketdata/access_token.json`
   - owner `sharemarket-marketdata`
   - mode `0400` (or `0640` with a dedicated group)
   - atomic temp-write + rename
3. The market-data unit reads only this snapshot. It never writes, refreshes or
   deletes it.
4. On invalid/expired token: health becomes `AUTH_EXPIRED`; the service stops
   publishing quotes and does not trigger ST login or token rotation.
5. Do not point the service at the ST live token path. Do not create a second
   Kite account. The same approved Kite application key may be used.

A separate Kite session under the same app is a future option only after
verifying concurrent-session behavior. It must not be assumed safe.

**Bearer limitation:** Kite access tokens are not broker-enforced read-only.
Application code must not expose order methods, and the service must be isolated
so token theft does not become order capability.

## 4. Service identity / systemd

Proposed:

```text
sharemarket-marketdata:sharemarket-marketdata
/etc/sharemarket/marketdata.env                  0640 root:sharemarket-marketdata
/etc/sharemarket/marketdata/access_token.json    0400 sharemarket-marketdata
/var/lib/sharemarket-marketdata                  0750 sharemarket-marketdata
/opt/sharemarket/app/backend                     0755 root:root (read-only)
/opt/sharemarket/.venv                           0755 root:root
```

The unit uses:

```text
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=read-only
ProtectKernelTunables/Modules/ControlGroups/Clock=true
PrivateTmp/Devices=true
CapabilityBoundingSet=
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
ReadOnlyPaths=/etc/sharemarket/marketdata/access_token.json
ReadWritePaths=/var/lib/sharemarket-marketdata
MemoryMax=192M
CPUQuota=50%
TasksMax=64
TimeoutStopSec=20
```

The existing app under `/home/trader` is not traversable by a dedicated
`sharemarket-marketdata` user (`/home/trader` is `trader:trader 0750`). The
template therefore targets `/opt/sharemarket`; deployment must install a
read-only application copy there or grant a carefully reviewed ACL. The service
must not be run as `trader`.

## 5. Website behavior

- `/market` shows authenticated live quotes and feed health.
- Watchlist selections persist per user in the database.
- No credentials, tokens or Kite secrets are returned by the API.
- The service does not dynamically control Kite subscriptions yet; the feed
  token list remains operator-configured. The watchlist is a website selection,
  not yet a live Kite subscription command.
- ST remains read-only; no ST execution start/stop.
- Index-avg remains PAPER-only; no Target/partial logic added.

## 6. Tests

```text
Full backend:       660 tests OK
Marketdata app:      28 tests OK
Watchlist tests:      2 tests OK
Frontend typecheck: exit 0
Frontend production build: exit 0
Migration check:     no changes detected
```

Tests use fakes/temp state; no real Kite connection, token, order or Telegram
message was used.

## 7. Git status

Uncommitted changes include market-data service/UI, integration/test hardening,
systemd templates, docs and prior Phase E1 changes. Do not commit:

- `Index-avg/` and `STdailytouchzerodha/` nested repositories/runtime files.
- `.env`, token files, local databases, logs, spool data, backups.
- `github-ci-failures.txt`.
- Generated archives/build output.

The proposed commit plan remains in
`docs/implementation/limited_usage_git_handover.md`. No commit or push was made.

## 8. Deployment checklist

1. Back up the current deployment; do not modify ST files.
2. Add `kiteconnect` only after approval and pin the version.
3. Create `sharemarket-marketdata` identity/group and `/opt/sharemarket` read-only
   application/venv copy.
4. Create protected market-data token snapshot atomically; do not use the ST live
   token path.
5. Install protected env file and directories with the modes above.
6. Run `systemd-analyze verify` and `systemctl cat` without starting the unit.
7. Confirm the unit cannot read ST source/`.env`, Django `.env`, control keys or
   Telegram token.
8. Verify authenticated `/api/v1/marketdata/live/` only after a fake/validated
   feed; verify stale/disconnected behavior.
9. Verify `/market` and watchlist ownership in a browser.
10. Monitor RAM/CPU against the 1 vCPU / 961 MiB host before enabling.

## 9. Rollback

1. Stop/disable only `sharemarket-marketdata.service` after approval.
2. Remove only the service-owned token snapshot/state after approval.
3. Do not touch ST `.env`, token, services, scanner or order manager.
4. Restore the previous app copy/static build if needed.
5. Do not reverse migrations as part of market-data rollback.

## 10. Remaining blockers

- `kiteconnect` dependency approval and real feed validation.
- Protected token snapshot/user not created on VPS.
- ST live token mode 0644 and non-atomic writes remain a security defect; do not
  change without approved maintenance/rollback.
- Concurrent Kite session behavior unverified.
- Watchlist does not yet command live subscription changes.
- No Linux/VPS deployment, service installation or production migration.
- Frontend `dist` is generated and must remain untracked.

**Classification: NOT READY FOR STAGING.**
