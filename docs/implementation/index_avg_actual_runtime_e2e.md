# Index-avg PAPER — Actual Runner E2E Evidence

Date: 2026-12-12  
Mode: local Windows, PAPER only  
Original source: `D:\Projects\Index-avg` (read-only, unchanged)  
Adapter: `Index-avg/original_plugin/`  
Feed: `original_plugin/deterministic_feed.py`, loopback TCP, no Kite credentials

## 1. Runtime process

The Django runtime manager launched the fixed module:

```text
python -m original_plugin.main
```

Observed lifecycle:

```text
runtime.start() -> STARTING <pid>
runner status file -> status RUNNING, actual PID
duplicate start -> RuntimeBlocked("Index-avg PAPER runner is already running")
Stop-Process <pid> -> runtime.status() -> RECOVERY_REQUIRED
reason: runner process is no longer alive
runtime.stop() -> STOPPED, pid None
```

The manager now uses a Windows-safe process liveness check (`OpenProcess` +
`GetExitCodeProcess`, `STILL_ACTIVE`) and handles `os.killpg` absence on
Windows.

## 2. Actual original-engine session

A deterministic feed produced a bearish-to-bullish Supertrend reversal:

```text
SIGNAL       NIFTY CE, signal candle 14:00–14:05 IST
             marked high 24410, marked low 24160
             option NIFTYTESTCE, option SL 150
ENTRY_FILLED quantity 50, simulated ask 175, initial SL 150
SL_UPDATED   trailing active, SL moved to 175
SL_UPDATED   SL 175 -> 176
SL_UPDATED   SL 176 -> 185
EXIT_FILLED  bid 184, reason TRAILING_SL
TRADE_CLOSED entry 175, exit 184, quantity 50, P&L 450
```

The events were written by the actual runner to its JSONL file. The runner
used the original `papertrader.IndexEngine` and original `Store`.

## 3. Manual close through the authenticated endpoint

Session held an open original-engine position. Request:

```json
{
  "confirm": "CLOSE PAPER POSITION",
  "price": "181.5",
  "reason": "operator E2E close",
  "idempotency_key": "e2e-manual-2"
}
```

API response:

```text
HTTP 202
status: PENDING_RUNTIME
executed: false
queued: true
```

The runner consumed the command and wrote its result file. Result sync changed
the request to `COMPLETED`:

```json
{
  "request_id": "312644d3-b47b-49ff-bf73-eebeddea630a",
  "status": "COMPLETED",
  "trade_id": "NIFTY-20261212-140500-4462e"
}
```

Ingested result:

```text
Position: CLOSED
Trade: exit 181.5000, realised P&L 325.0000, reason "operator E2E close"
Audit: index_paper.manual_close.requested -> SUCCESS
Audit: index_paper.manual_close.completed -> SUCCESS
```

The earlier `PENDING_RUNTIME` response was not treated as a successful close.

## 4. Crash recovery

With an open original-engine position:

```text
BEFORE        RUNNING <pid>
kill <pid>    unexpected termination
AFTER_KILL    RECOVERY_REQUIRED
              "runner process is no longer alive"
restart       RUNNING
telemetry     RECOVERY: restored OPEN PAPER position NIFTYTESTCE
              stop 150, quantity 50, no new entry
```

The restored position retained its trade ID, entry, SL and quantity. The
engine did not create a new entry during restore.

## 5. Browser

Authenticated browser session:

`/live/index-monitor`

After actual runner telemetry ingestion, the page showed:

- Running runner heartbeat
- 1 signal, 1 paper entry, 1 closed trade
- Realised P&L +325.00
- `Manual Close Requested`
- `Manual Close Completed`
- `Trade Closed`
- ingestion file `index-paper-e2e.jsonl` with 14 processed / 0 quarantined

Screenshot:

`docs/implementation/screenshots/index-paper-actual-runner-1440.png`

No telemetry was seeded for this final browser run. This browser capture predates
the strict ownership migration; current non-admin APIs require
`INDEX_PAPER_OWNER_EMAIL` (or explicit owner assignment) before the same rows are
visible. Cross-user API/queryset tests pass; a post-ownership browser rerun is
listed as remaining evidence.

## 6. Test evidence

```text
Full backend suite: 647 tests OK
apps.index_paper: 25 tests OK
original_plugin: 11 tests OK
legacy paper_service: 19 tests OK (1 Windows skip)
frontend typecheck: exit 0
frontend production build: exit 0
Python compileall: exit 0
git diff --check: exit 0
```

## 6.1 Additional local reliability gates

- Two-user ownership tests: non-admin users see only owned positions/trades/events and cannot close another owner's position or control its runtime.
- Two open positions across NIFTY and BANKNIFTY restore with `active_sl` state in the adapter test.
- Two open trades on one index: actual runner status `RECOVERY_REQUIRED`, `RECOVERY_ERROR` telemetry, no restored position and no new execution.
- Fresh Django process: `RUNNING` while the PID was alive; after kill, `RECOVERY_REQUIRED` with “runner process is no longer alive”.
- Duplicate close command files: one `MANUAL_CLOSE_REQUESTED`, one `MANUAL_CLOSE_COMPLETED`, one completed request.
- Invalid config: `FAILED` with `FileNotFoundError`; unavailable feed: `FAILED` with `WinError 10061`; missing Python: startup raises `FileNotFoundError` and status is `FAILED`; all cleaned to `STOPPED`.
- Two-index actual process: NIFTY (entry 175, SL 165) and BANKNIFTY (entry 210, SL 200) both restored; zero `ENTRY_FILLED` events during recovery.
- Missing owner: spool ingestion raises `IndexPaperOwnerMissing` and writes no events.
- Browser ownership: owner A screenshot `ownership-owner-a-1440.png`; owner B screenshot `ownership-owner-b-1440.png` shows no positions/trades/events and disabled runtime controls.
- Notification fake-provider suite: 23 tests covering success, retryable, permanent, 429, uncertainty, late success and duplicate dispatch.
- Shutdown-timeout and Linux SIGTERM-ignore behavior remain BLOCKED on Windows; procedure is in `linux_staging_validation.md`.

## 7. Security checks

- `papertrader/engine.py` and `main.py` contain no `place_order`,
  `modify_order` or `cancel_order`.
- Adapter constructs `NullTelegram`; no direct Telegram delivery.
- No Kite order client/credentials are constructed in the runner.
- Index Paper uses separate tables and PAPER provenance.
- Runtime status and start/stop require authentication and `paper.operate`.
- Manual close requires `paper.operate`; unauthenticated request is rejected.
- A non-`paper.operate` user receives HTTP 403.

## 8. Remaining BLOCKED

1. Multiple open positions and reconciliation-required halt/recovery were
   exercised at adapter level and in process-level reconciliation tests, but
   the complete Linux systemd-managed two-index session remains to be run.
2. Cross-user Index Paper isolation is implemented and covered by API/queryset
   tests plus local browser screenshots. A deployment-specific browser repeat
   remains for the staging host.
3. Real KiteTicker/instrument/depth/reconnect behavior is not validated.
   Required: Linux market-data feed with credentials and a recorded session.
4. Telegram delivery is not exercised. Required: outbox worker against a
   non-production provider and uncertain/retry evidence.
5. VPS/systemd/capacity and production deployment are out of scope and not
   performed.
