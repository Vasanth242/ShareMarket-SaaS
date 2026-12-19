# Phase E1 — Existing Zerodha Environment and Website Market Data

Date: 2026-12-19
Scope: read-only VPS inspection + local implementation. No VPS changes, real
orders, Telegram messages, token writes or strategy edits.

## 1. Existing environment — names only

Verified on the VPS by listing variable names only; no values were read:

```text
KITE_API_KEY
KITE_API_SECRET
KITE_DEV_EMAIL
KITE_DEV_PASSWORD
ZERODHA_USER_ID
ZERODHA_PASSWORD
TOTP_SECRET
TELEGRAM_BOT_TOKEN
TELEGRAM_CHAT_ID
```

Existing ST service environment (from systemd, no secret values):

```text
ST_TELEMETRY_ENABLED=1
ST_TELEMETRY_DIR=/home/trader/sharemarket-staging/data/st-telemetry
```

ST access-token path:

```text
/home/trader/STdailytouchzerodha/tokens/access_token.json
```

Observed permissions: `trader:trader 0644`, 99 bytes. This is a security issue:
the token is readable by any local user.

## 2. Existing authentication flow

`STdailytouchzerodha/auth.py`:

1. Reads `KITE_API_KEY` / `KITE_API_SECRET` via `config.py`.
2. Opens `KiteConnect.login_url()` with Selenium/Chromium.
3. Enters `ZERODHA_USER_ID`, password, and TOTP from `TOTP_SECRET`.
4. Extracts the `request_token` redirect.
5. Calls `kite.generate_session(request_token, api_secret)`.
6. Writes `tokens/access_token.json` with `access_token` and `created_at`.
7. `get_kite()` validates the token with `kite.profile()`; on failure it deletes
   the token and performs a new login.
8. Starts the original scanner as a subprocess. ST remains the sole LIVE engine.

The token file write is **not atomic** (direct `json.dump` to the same path) and
the token has the account's full Kite permissions.

## 3. Token-sharing feasibility

Technically, the existing access token can authenticate a separate read-only
KiteTicker connection. It is a per-app/user session token and both clients may
use it.

However, direct sharing of the live ST token file is **not recommended**:

- ST `auth.py` can delete/recreate the token during login/validation.
- The write is non-atomic; a reader can see a partial JSON document.
- The file is mode 0644, exposing the credential to local users.
- The token carries order authority even if the market-data process never calls
  an order method.
- Kite session/token rotation behavior for concurrent clients has not been
  verified on this account.
- A market-data process must never refresh, rotate or invalidate the ST token.

### Recommended design

- **ST remains the sole token owner.** Do not modify ST `.env` or `auth.py` in
  this phase.
- Publish a protected read-only token snapshot for the market-data identity,
  e.g. `/etc/sharemarket/marketdata/access_token.json`, owned by a dedicated
  service user, mode `0400` (or `0640` with a dedicated group).
- The market-data process opens the snapshot read-only, never writes it and never
  attempts reauthentication.
- If the snapshot is missing/stale, the service reports `AUTH_EXPIRED` and stops
  publishing quotes. It must not call ST login or rotate the token.
- A same-app separate login token is a future alternative, but only after
  verifying Kite's concurrent-session behavior. Do not create a second account or
  duplicate the API secret.

## 4. Implemented service architecture

```text
protected token snapshot + KITE_API_KEY
        |
        v
run_marketdata_service
  -> KiteTickerStream (KiteTicker, no order methods)
  -> timestamp/duplicate/stale validation
  -> reconnect + subscription restore
  -> atomic latest.json
        |
        v
GET /api/v1/marketdata/live/ (authenticated)
        |
        v
ShareMarket frontend (polling; no credentials)
```

Files:

- `backend/apps/marketdata/providers/kite.py`
- `backend/apps/marketdata/service.py`
- `backend/apps/marketdata/management/commands/run_marketdata_service.py`
- `backend/apps/marketdata/live_views.py`
- `backend/apps/marketdata/tests/test_kite.py`
- `backend/apps/marketdata/tests/test_service.py`
- `ops/systemd/sharemarket-marketdata.service`

The service has no order-placement, modification or cancellation methods. It
does not import an order-capable client. It does not expose the token to Django.

## 5. Service permissions

Proposed deployment identities:

```text
sharemarket-marketdata:sharemarket-marketdata
/etc/sharemarket/marketdata.env                 0640 root:sharemarket-marketdata
/etc/sharemarket/marketdata/access_token.json   0400 sharemarket-marketdata
/var/lib/sharemarket-marketdata                 0750 sharemarket-marketdata
```

The service user must:

- read only its env file and token snapshot;
- write only `/var/lib/sharemarket-marketdata`;
- not read the ST tree, ST `.env`, Django `.env`, control keys or Telegram token;
- not have broker order credentials.

Django only reads `latest.json`; it never reads the market-data token.

## 6. Website configuration

- `/api/v1/marketdata/live/` is authenticated and returns quotes/health only.
- ST Daily Touch remains a read-only monitor; its original external execution is
  unchanged.
- Index-avg configuration remains PAPER-only and separate.
- Market watchlist/user-selected instruments are not yet implemented; the
  service currently subscribes from `MARKETDATA_INSTRUMENT_TOKENS`.
- Zerodha connection UI remains status/validation only; it must not store or
  display credentials or start another execution engine.

## 7. Tests

```text
Marketdata app: 26 tests OK
Kite adapter: 4 fake tests OK
Service/state: 3 tests OK
Full backend suite: 658 tests OK
Frontend typecheck/build: exit 0
Migration check: no changes detected
```

Tests use fake tickers/transports and temporary state files. No network, token
value, broker order or Telegram call was used.

## 8. Deployment and rollback

Do not deploy until approved.

Deployment outline:

1. Back up the current deployment; do not modify ST files.
2. Create `sharemarket-marketdata` identity and protected directories.
3. Create a read-only market-data token snapshot through the approved operator
   process; never copy ST `.env` into the web app.
4. Set `MARKETDATA_KITE_API_KEY` (same approved app key), token snapshot path,
   instrument-token mapping, state path and stale threshold in
   `/etc/sharemarket/marketdata.env`.
5. Install/verify `sharemarket-marketdata.service`; verify it cannot read ST
   source/token/control files.
6. Start only after a non-production/fake transport test and a read-only token
   validity check; monitor fresh/stale health.
7. Verify `/api/v1/marketdata/live/` authenticated response; never expose token.

Rollback:

1. Stop/disable `sharemarket-marketdata.service`.
2. Remove only the service-owned state/token snapshot after approval.
3. Leave ST `.env`, ST token/auth and ST services completely untouched.
4. Restore previous app release; do not run migrations as part of this rollback.

## 9. Blockers / required inputs

- `kiteconnect` is not installed in backend requirements; approve adding it or an
  approved equivalent.
- The existing ST token is mode 0644 and non-atomically rewritten; create a
  protected snapshot or token broker before sharing.
- The VPS has no `sharemarket-marketdata` service account; create it only after
  approval.
- Concurrent Kite session behavior is unverified; do not create a second token
  until tested.
- No real market-data credentials were accessed; no real feed test was run.

**Phase E1 status: local service architecture PASS; production token sharing
BLOCKED pending protected token-snapshot/user and credentials approval.**
