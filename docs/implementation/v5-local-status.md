# v5 local implementation status — 12 December 2026

> **SUPERSEDED (20 December 2026):** the active strategy is now **Index-ST PAPER**
> (`index-st-paper`). Index-avg is retained only as historical/legacy code and is
> disabled by default. See `docs/implementation/index_st_migration.md`.

This is a factual status report for the local Windows workspace. Nothing was deployed, installed on the VPS, committed or enabled against production.

**Deployment readiness classification:** **READY FOR LINUX STAGING**

This classification means all local gates completed successfully and the release
is ready for a read-only VPS audit followed by the Linux staging procedure. It
does **not** mean Linux staging, real Kite feed validation, a full market-session
parity run, or production deployment has passed.

## Critical source correction

The actual `D:\Projects\Index-avg` entry point is `main.py` + `papertrader/` (multi-index Supertrend PAPER), not `Index-avg/ignite_zerodha.py`. The existing `Index-avg/paper_service/` was built around the unrelated older NIFTY strike/reference file and is now **legacy**.

A new source-faithful adapter exists at `Index-avg/original_plugin/`; it imports the external `papertrader.IndexEngine` from a configurable source directory without editing it.

## Implemented and locally tested

### Notification outbox / Telegram

- `backend/apps/notifications/models.py`
  - `NotificationOutbox` and `NotificationAttempt`
  - lease/attempt/fencing fields and extended statuses
- `backend/apps/notifications/outbox.py`
  - idempotent enqueue
  - SQLite-safe conditional claim
  - attempt history and fenced results
  - expired-lease recovery
  - conservative `DELIVERY_UNCERTAIN`
- `backend/apps/notifications/channels/telegram.py`
  - stdlib HTTP client
  - 3s connect / 7s read / 10s total settings
  - 2xx / 429 / 4xx / 5xx / timeout classification
  - token never included in errors
- `backend/apps/notifications/management/commands/dispatch_notification_outbox.py`
- `retry_notifications.py` alias
- migration `notifications/0003_outbox.py`
- Tests: **23 passed** (`apps.notifications`; includes new outbox tests)

### Index-avg PAPER ledger / APIs

- `backend/apps/index_paper/`
  - `IndexPaperEvent`
  - `IndexPaperOrder`
  - `IndexPaperPosition`
  - `IndexPaperTrade`
  - `IndexPaperIngestionState`
  - `IndexPaperQuarantine`
  - JSONL ingestion with lock, offsets, idempotency and quarantine
  - APIs:
    - `GET /api/v1/index-paper/overview/`
    - `GET /api/v1/index-paper/events/`
    - `GET /api/v1/index-paper/orders/`
    - `GET /api/v1/index-paper/positions/`
    - `GET /api/v1/index-paper/trades/`
    - `GET /api/v1/index-paper/health/`
    - `POST /api/v1/index-paper/ingest/` (`integration.manage`)
- migration `index_paper/0001_initial.py`
- Tests: **25 passed**

### Paper broker kernel

- `Index-avg/paper_service/state.py`
  - WAL SQLite store, atomic order upserts and halt metadata
- `Index-avg/paper_service/halt.py`
  - `HaltGate`, in-flight callback tracking
- `Index-avg/paper_service/broker.py`
  - no Kite client or credentials
  - retain `PAPER_TRADING` runtime compatibility
  - all-or-none entry logic
  - SL `TRIGGER_PENDING → TRIGGERED → PARTIALLY_FILLED/COMPLETE`
  - gap/no-liquidity means no fill
  - partial fill persists actual quantity and trips halt
  - `PaperViolation` for unrecognized order operations
  - market exit without bid produces no fabricated fill
- Tests: **6 passed**

### Original Index-avg adapter

- `Index-avg/original_plugin/`
  - `loader.py` loads `papertrader.IndexEngine` from `INDEX_AVG_SOURCE_DIR` without editing it.
  - `engine_adapter.py` adds telemetry hooks only; strategy methods delegate to the original.
  - `runner.py` builds original engines, reads instruments/history, restores state, assembles 5-minute spot candles, dispatches option quotes, and runs forced-exit checks.
  - `telemetry.py` emits `ENGINE_EVENT`, `SIGNAL`, `POSITION_SNAPSHOT` and `TRADE_CLOSED` JSONL.
  - `main.py` is the process entry point.
- Tests: **11 passed** (`original_plugin`: adapter construction/telemetry/no-order scan + setup/entry/SL/trailing/reversal/forced parity + manual close + single/two-position restore + reconciliation block).
- Plugin registration: `index-avg-paper`, name `Index-avg — PAPER Trading`, catalog seed migration `index_paper/0002_seed_strategy.py`.
- The actual adapter was exercised as a managed process against a deterministic feed; see the E2E evidence below.

### Runtime and manual close

- `IndexPaperRuntimeState`-backed `/api/v1/index-paper/runtime/` status/start/stop APIs.
- Start uses a fixed `python -m original_plugin.main` process, not an arbitrary command string. The manager tracks the actual PID/status heartbeat file, rejects duplicate starts, detects dead/stale processes, supports managed stop/restart and Windows-safe PID checks.
- `paper.operate` permission added; start/stop require typed confirmation and audit; unauthenticated runtime requests are rejected.
- `IndexPaperManualCloseRequest` validates open paper position, permission, price and idempotency, writes an audit record, publishes a fixed command file when the runtime is running, and syncs runner result files into `COMPLETED`/`FAILED` with audit.
- Actual local run: manual close was queued (`queued: true`), consumed by the runner, returned `COMPLETED`, and produced a closed trade at ₹181.50 with ₹325.00 P&L.
- Tests: runtime auth, blocked start, manual-close idempotency/result sync, ownership isolation included in `apps.index_paper` (25 tests total).

### Actual-runner E2E evidence

- The actual `original_plugin` process was launched by the Django runtime manager against a deterministic loopback feed using the original `IndexEngine`.
- Actual signal, simulated entry, trailing SL updates, exit and completed trade were observed.
- A second actual session kept the position open; an authenticated manual-close request was queued and consumed by the runner, then ingested and displayed.
- Browser `/live/index-monitor` was opened at 1440px with no seeded telemetry for this final run. It displayed the actual runner heartbeat, closed trade, manual-close events and audit-backed result.
- Screenshot: `docs/implementation/screenshots/index-paper-actual-runner-1440.png`.
- Detailed command/result evidence: `docs/implementation/index_avg_actual_runtime_e2e.md`.

### Legacy paper service

`Index-avg/paper_service/` remains in the tree only as a legacy implementation based on `ignite_zerodha.py`. It is not the original Supertrend strategy and must not be used to claim Index-avg parity.


- `Index-avg/paper_service/feed.py`
  - validated tick parsing
  - freshness, duplicate and out-of-order rejection
  - Unix-socket client with buffered line handling
  - reconnecting supervisor with bounded backoff and stop event
  - data-only `FeedData` facade
  - lazy `KiteMarketFeed` market-data adapter (no order methods)
- `Index-avg/paper_service/feed_service.py`
  - Unix-socket feed service
  - fake source for tests
  - `KiteMarketSource` ticker/data adapter with no order calls
- `Index-avg/paper_service/feed_main.py`
- `Index-avg/paper_service/runner.py`
  - loads the original `ignite_zerodha.py` without editing it
  - sets `PAPER_TRADING=False` only in the isolated process
  - uses `PaperBroker`/`PaperKiteShim`; no Kite client or credentials
  - guarded `Ignite` subclass around `on_ticks`, signal timer, entry thread, monitor and exits
  - feed validation/reconnect before strategy delivery
  - persisted day/reference/contracts and same-day restore
  - halt stops the feed loop and persists halt state
- Tests: **6 broker + 6 feed + 4 parity/runner + 2 halt-gate + 1 skipped Unix-socket test**.
  - day/reference/contract parity against original
  - signal decision trace parity
  - runner start/stop without Kite client
  - same-day persisted day restore
  - feed stale/duplicate/out-of-order/missing-depth/reconnect cases

### Control protocol

- `ops/control_agent/agent.py`
  - HMAC/canonical request verification
  - nonce/replay store
  - fixed ST/PAPER action allowlists
  - exact unit mapping
  - fakeable systemctl runner
- `ops/control_agent/main.py`
- Tests: **7 passed**

### Reconciliation export/snapshot

- `ops/reconcile/export_state.py`
  - allowlisted file copy
  - atomic temp files and manifest-last publication
- `ops/reconcile/snapshot.py`
  - signed snapshot generation
  - account/signature/freshness/replay verification
- Tests: **2 passed**

### Frontend

- `frontend/src/services/indexPaper.ts`
- `frontend/src/features/live/IndexPaperMonitorPage.tsx`
- route `/live/index-monitor`
- nav entry and dashboard link
- `npm run typecheck`: **exit 0**
- `npm run build`: **exit 0** (production NODE_ENV)
- Existing `IndexPaperPage` remains as the legacy/replay view.

### Local migrations

- `notifications/0003_outbox.py` applied to the local development DB.
- `index_paper/0001_initial.py`, `0002_seed_strategy.py`, `0003_runtime.py` and `0004_ownership.py` applied to the local development DB.
- `manage.py check`: clean.
- `makemigrations --check`: no changes detected.
- Full backend suite with `config.settings.testing`: **660 tests OK**.
- Focused `apps.index_paper`: **26 tests OK**.
- Focused `apps.notifications`: **23 tests OK**.
- Original plugin: **11 tests OK**.
- Legacy paper service: **19 tests OK**, with **1 Windows-only skip**.
- Control-agent operations: **7 tests OK**.
- Reconciliation operations: **2 tests OK**.
- Frontend `npm run typecheck`: **exit 0**.
- Frontend `npm run build`: **exit 0**.
- Backend `compileall`: **exit 0**.
- `makemigrations --check --dry-run`: **No changes detected**.
- `git diff --check`: **exit 0**.

### Reliability gates completed locally

- Cross-user ownership: events, orders, positions, trades, ingestion state, manual-close requests and runtime state now carry an owner. Non-admin APIs filter to the authenticated owner.
- Ownership tests: two users cannot read each other's positions/trades/events/overview or operate the other's runtime/manual close.
- Multiple-position restore: adapter test restores NIFTY and BANKNIFTY open positions with their SL state.
- Reconciliation block: two open trades on one index produce `RECOVERY_ERROR`, `RECOVERY_REQUIRED` runtime status, no restored position and no new strategy execution.
- Django restart: a fresh Django process saw `RUNNING` while the runner was alive; after killing it, a fresh process saw `RECOVERY_REQUIRED`.
- Duplicate command: two copies of the same close command produced one `MANUAL_CLOSE_COMPLETED` event and one completed request.
- Startup failures: missing config, unavailable feed and missing Python executable all produced `FAILED` status and safe `STOPPED` cleanup.
- Missing `INDEX_PAPER_OWNER_EMAIL`: ingestion fails closed with `IndexPaperOwnerMissing`; no unowned event is written.
- Two-index actual process: NIFTY and BANKNIFTY restored together with SL/trailing state; zero `ENTRY_FILLED` events during recovery.
- Browser ownership: owner A sees the actual runner rows; owner B sees zero positions/trades/events and a restricted runtime banner with disabled controls.
  - `docs/implementation/screenshots/ownership-owner-a-1440.png`
  - `docs/implementation/screenshots/ownership-owner-b-1440.png`
- Notification fake-provider tests: success, retryable, permanent, 429, uncertainty, late success and duplicate dispatch; 23 notification tests pass.
- Deployment review: `docs/implementation/deployment_package.md`; `config.settings.staging` added; systemd PAPER unit corrected to `original_plugin.main`.
- Linux-only procedure: `docs/implementation/linux_staging_validation.md`; not run.
- Staging settings local check: `manage.py check --settings=config.settings.staging` exit 0 with ephemeral secret/Fernet values; `collectstatic --dry-run` exit 0 (154 files).

## Not implemented / BLOCKED

1. **Original Index-avg adapter:** actual deterministic process, original-engine execution, telemetry, browser display, manual close and single-position recovery are demonstrated; real Kite feed and full market-session behavior remain unvalidated.
2. **Actual Django-to-agent dispatch.** The control protocol library exists, but `dispatch_command()` is still not wired to a socket client and the two systemd agents are not installed.
3. **Reconciliation production helper.** Export/snapshot builders exist locally; no systemd units, Kite credential, permission installation, or host validation exists.
4. **VPS/systemd permissions and sandbox.** Templates are present under `ops/systemd/`, but nothing was installed, started, stopped or validated on the host.
5. **Telegram enabled runtime.** No token/chat configured; no live Telegram send was attempted.
6. **ST start/stop UI and dashboard dual control cards.** The existing ST monitor/dashboard were not rewired to command dispatch.
7. **Full parity suite.** Parity covers setup/entry/SL/trailing/reversal/forced exit; a full market-session trace is still not compared against the original main loop.
8. **Actual broker credential boundary.** No separate reconciliation token, feed token, key rotation or host permission audit has been performed.
9. **Capacity gate at ~458 MiB RAM / 1 GiB swap.** Not measured for the new services.
10. **`config.settings.staging`** exists and passes a local `check` with ephemeral environment secrets; no staging host import/deployment has run with real secrets.
11. **Persistence split:** the legacy `PaperStore` remains for legacy code; the actual adapter uses the original `papertrader.Store`. The one/two-position adapter restores are covered, but a two-index running-process restore is still pending.
12. **Full runner-to-Django event path** is demonstrated with the deterministic feed and actual runner; real Kite feed is not.
13. **Halt race tests.** Broker partial-fill halt and in-flight gate primitives are tested, but concurrent monitor/tick/timer race tests are not complete.
14. **Full feed/candle assembly parity** with the original main loop over a complete market session is not validated.
15. **Original recovery:** single-position and reconciliation-blocked process recovery are demonstrated; a two-index running-process restoration remains pending.
16. **Dynamic feed subscription** is implemented at the adapter/feed protocol level but not validated against KiteTicker.
17. **Production `config.json`** is not provisioned; a sanitized deterministic test config exists.
18. **Legacy `paper_service`** is not the actual Index-avg strategy and must not be selected for the `index-avg-paper` plugin.
19. **Process-level multiple-index session** is not run; two-position restore is covered at adapter level and same-index reconciliation at process level.
20. **Shutdown timeout** is not tested on Windows; a process that ignores SIGTERM requires Linux verification.
21. **Real KiteTicker feed/depth/reconnect** is not validated; the E2E used the deterministic loopback provider.
22. **Actual Telegram delivery** is not run; no production token/chat is configured.
23. **Cross-user browser verification** was exercised locally with owner A and owner B screenshots; the Linux staging environment still requires a host-specific repeat if deployment ownership differs.
24. **Staging host/systemd/capacity** is reviewed only as templates; no VPS access or deployment occurred.

## Latest verification commands and exact results

```text
manage.py test --settings=config.settings.testing
Ran 660 tests — OK

apps.notifications
23 tests — OK

apps.index_paper
26 tests — OK

Index-avg/paper_service tests
19 tests — OK (1 Unix-socket test skipped on Windows; 18 passed)

Index-avg/original_plugin tests
11 tests — OK

ops/control_agent tests
7 tests — OK

ops/reconcile tests
2 tests — OK

npm run typecheck — exit 0
npm run build — exit 0
python -m compileall -q . — exit 0
manage.py makemigrations --check --dry-run — No changes detected
git diff --check — exit 0
```

The release is ready for a read-only VPS audit and Linux staging. No Linux
host validation, production deployment, live broker order or production
Telegram send has occurred.
