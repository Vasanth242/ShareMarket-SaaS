# Phase B/C — Market Data, Broker Integration and Test Reliability

Date: 2026-12-19
Scope: local implementation only. No VPS, broker account, real order, Telegram
message, strategy source change or deployment was made.

## 1. Files changed

### Test reliability
- `backend/apps/core/tests/phase12_base.py` — catalogue availability guard in
  coexistence test setup.
- `backend/apps/index_paper/tests/test_original_telemetry.py` — external source
  test now skips cleanly when the nested Index-avg checkout is absent.
- `backend/apps/strategies_runtime/tests/test_coexistence.py` — existing test
  retained; no assertions weakened or hidden.

### Market data
- `backend/apps/marketdata/providers/kite.py` — Kite REST/ticker provider,
  reconnect, subscriptions, tick validation, duplicate/stale handling and health.
- `backend/apps/marketdata/tests/test_kite.py` — deterministic fake transport and
  fake ticker tests; no network or credentials.

### ST outbox / ledger
- `backend/apps/integration/st_telemetry_ingest.py` — optional ST event mapping
  into the durable notification outbox.
- `backend/apps/integration/services.py` — snapshot materialization of
  `ExternalOrder`, `ExecutionEvent`, reconciliation runs/issues and critical
  `RiskEvent`.
- `backend/apps/integration/tests/test_st_notifications.py`
- `backend/apps/integration/tests/test_ingest.py`

### Configuration / documentation
- `backend/config/settings/base.py` — `ST_NOTIFICATIONS_ENABLED`,
  `INDEX_AVG_MANAGED_BY_SYSTEMD`.
- `backend/.env.example` — ST/PAPER/Telegram names.
- `ops/systemd/index-paper*.service`, control-agent units, notification unit.
- `docs/implementation/v5-local-status.md`, `docs/PROJECT_COMPLETION_AUDIT.md`,
  `docs/implementation/phase_a_source_verification.md`.

## 2. Test isolation

A full run produced an order-dependent `InstanceError: User is not entitled to
strategy 'index-avg'` in the coexistence suite. The test passed in isolation and
in a subsequent full run. The likely shared state was catalogue availability
(`Strategy.is_available`) observed from an earlier test/module.

Fix: `Phase12TestCase.setUp` now repairs the test catalogue availability for both
test strategies before creating subscriptions. No skip or assertion weakening was
used. Two consecutive full runs after the guard both passed:

```text
RUN=1  Ran 658 tests — OK
RUN=2  Ran 658 tests — OK
```

The exact original failing order was not reproducible on demand; the guard makes
the suite independent of that catalogue state. Further test-order sharding should
still be used in CI.

## 3. KiteTicker implementation

`KiteMarketDataProvider` and `KiteTickerStream` implement:

- REST instrument mapping (`NSE:SYMBOL` / `NFO:SYMBOL`).
- token-to-instrument mapping.
- `subscribe` / `unsubscribe`.
- `MODE_FULL` subscription on connect.
- subscription restoration after reconnect.
- controlled exponential reconnect with a stop event.
- connection, running and last-error health.
- last-tick age and freshness.
- tick timestamp parsing to IST.
- future/stale tick rejection.
- duplicate/out-of-order sequence rejection.
- bid/ask depth extraction.
- listener delivery of `StreamEvent`.
- graceful `stop()` / ticker close.
- no credential values in logs or errors.

The default ticker factory imports `kiteconnect` only when a real provider is
used. `kiteconnect` is not installed in backend requirements, so the real network
path is not runnable yet. Tests inject a fake ticker and fake REST client.

## 4. Authentication implementation

Not completed. Existing code only validates credential structure and encrypts
the generic credential blob. There is no Kite login URL, request-token exchange,
access-token session table, expiry/refresh workflow or reauthentication endpoint.

Reason: this requires approved Kite API credentials, redirect configuration and
an actual broker authorization flow. No credentials were requested or read.

**BLOCKED** pending explicit operator approval and credentials. The exact user
actions will be documented in the next phase; no credential should be pasted
into chat or source.

## 5. Order lifecycle implementation

Not completed. `backend/apps/brokers/adapters/zerodha.py` remains a deliberate
skeleton: it validates credential structure only and all order capabilities are
disabled. No real or mocked order endpoint is exposed through ShareMarket.

Reason: enabling a broker order adapter without an approved transport, token
session and explicit LIVE authorization would create a production trading path.
The existing safety model deliberately prevents this. A mock-only lifecycle
should be added only with a separate broker transport abstraction and an explicit
feature flag, not by weakening `PHASE6_ENABLED_CAPABILITIES`.

**BLOCKED** pending broker SDK dependency decision, approved credentials and
explicit LIVE testing authorization. No order was placed, modified or cancelled.

## 6. ST execution bridge

Implemented locally:

- ST telemetry events can be mapped to durable `NotificationOutbox` rows behind
  `ST_NOTIFICATIONS_ENABLED`.
- Snapshot ingestion now materializes orders, append-only execution events,
  reconciliation runs/issues and critical risk events.
- Duplicate outbox delivery is prevented by the existing dedupe key.
- ST remains read-only from ShareMarket; no second ST order manager was created.

Still missing:

- Mapping every ST telemetry event to the control-plane `ExecutionEvent` ledger.
- Linking `STExecution` rows to `ExecutionEvent` and `ExternalOrder` consistently.
- Materializing ST order lifecycle events that the original ST application does
  not persist (orders/events arrays are currently empty).
- A scheduler/timer to run `ingest_st_telemetry` and outbox dispatch.

## 7. Index-avg PAPER isolation

Preserved:

- Original `IndexEngine` imported through `original_plugin/loader.py`.
- No strategy algorithm edits.
- No Target 1/Target 2 or partial-exit invention; the original engine has no such
  model.
- No broker order client or order credentials in the PAPER runner.
- PAPER telemetry and tables remain separate from ST LIVE.
- `INDEX_AVG_MANAGED_BY_SYSTEMD` prevents Django `Popen` from creating a second
  runner in staged mode.

The actual external feed uses the existing `Index-avg/paper_service` KiteTicker
service; the new SaaS Kite provider is not yet wired to the external PAPER runner.
That integration remains blocked on Linux/feed credentials.

## 8. Test results

```text
Full backend suite:       660 tests OK
Index Paper:               26 tests OK
Notifications:             23 tests OK
Market data app:           28 tests OK
Kite adapter:               4 tests OK
Market-data service:        3 tests OK
ST outbox tests:            2 tests OK
Snapshot materialization:   1 test OK
Control agent:              7 tests OK
Reconciliation:             2 tests OK
Original adapter:          11 tests OK
Frontend typecheck:        exit 0
Frontend production build: exit 0
Migration check:           No changes detected
```

Repeated full suite: two consecutive runs both 655 OK.

## 9. Remaining blockers

1. **Kite authentication/session** — no approved credentials or login flow.
2. **KiteTicker real connection** — `kiteconnect` not installed; no network test.
3. **Zerodha order lifecycle** — intentionally disabled; no mock transport wired.
4. **Background scheduler/worker tier** — `apps.jobs` is still a null/inline seam;
   only external systemd timers exist.
5. **ST execution materialization** — snapshot path improved, but telemetry-to-
   `ExecutionEvent` and ST order lifecycle are not complete.
6. **Linux staging** — SIGTERM/SIGKILL, feed reconnect, run-permission and recovery
   tests not run.
7. **VPS** — Index-avg source, migrations, service identities and tables remain
   absent per the read-only audit.
8. **Frontend** — platform settings, live orders, monitoring and instance config
   editing still missing.

## 10. Exact user input / authorization required

To proceed safely:

1. Approve adding `kiteconnect` (or an approved equivalent) to the backend
   dependency set.
2. Provide/authorize a non-production Kite API key and access token through the
   approved secret mechanism — do not paste them into the conversation.
3. Approve a specific Kite login/redirect URL and token-storage design.
4. Approve a mock-only broker transport phase before any LIVE capability is
   enabled.
5. Approve a signed/controlled ST command transport if ST start/stop from
   ShareMarket is required.
6. Approve a Linux staging window for feed/recovery tests and VPS migration.

No real credentials were accessed.

## 11. Next recommended phase

1. Add a mock-only Zerodha transport contract and deterministic order lifecycle
   tests (place/modify/cancel/reject/partial/timeout/reconcile) without enabling
   capabilities.
2. Add a session model and login-url/callback/refresh API with mocked exchange.
3. Add systemd timer templates and a persisted job-runner seam for periodic
   ingestion/outbox/health commands.
4. Wire the new Kite provider into an isolated feed process and validate with
   fake/network-free data before any broker-authorized feed test.
5. Perform the Linux staging checks only after those gates pass.

**Classification: NOT READY FOR STAGING.**
