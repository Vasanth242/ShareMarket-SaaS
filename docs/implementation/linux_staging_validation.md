# Linux Staging Validation Procedure — Index-avg PAPER

Status: **PROCEDURE ONLY. NOT RUN.** No Linux host or VPS was accessed.

Use a disposable staging host. Do not point this at a live broker account.

## 1. Runner shutdown timeout / SIGKILL fallback

Goal: prove `runtime.stop()` leaves `FAILED` after timeout, then cleans up.

1. Configure a test PAPER runtime with `INDEX_AVG_SHUTDOWN_TIMEOUT=3`.
2. Start the runner through the Django runtime API.
3. For the timeout test only, start a disposable runner process that ignores
   SIGTERM. Do not install this variant as a service and do not give it broker
   credentials.
4. Call the owner-authorized stop endpoint.
5. Record:
   - elapsed time,
   - `runtime.status` status,
   - `last_error` (expected `runner did not stop within timeout`),
   - whether the child PID and descendant feed/child processes are gone,
   - `ps`/`pstree` output.
6. Call stop again and confirm safe `STOPPED` cleanup.
7. Repeat with a normal runner and verify graceful `STOPPED`.

Do not mark this passed on Windows.

## 2. Feed failure and dependency handling

1. Start Django and the runner with the feed unit stopped.
2. Confirm runner status becomes `FAILED` with a connection error.
3. Start the feed unit.
4. Confirm service dependency ordering (`Requires`/`BindsTo`/`After`) and
   restart behavior.
5. Stop the feed while the runner is running and verify the runner does not
   claim healthy/fresh data.
6. Confirm no broker order call occurs in any feed or runner log.

## 3. Recovery and reconciliation

1. Seed the disposable PAPER Store with two open trades on one index.
2. Start the runner. Expected: `RECOVERY_ERROR`, `RECOVERY_REQUIRED`, no new
   entry.
3. Seed valid open trades for NIFTY and BANKNIFTY. Expected: both restored with
   SL/trailing state and zero new entries while no fresh quotes are present.
4. Kill the runner with `kill -9`; verify `RECOVERY_REQUIRED`.
5. Restart through the runtime API and verify recovery.
6. Restart Django while the runner is alive; verify PID/heartbeat/status.
7. Restart Django while the runner is dead; verify `RECOVERY_REQUIRED`.

## 4. File and secret boundaries

Check as the service users:

```bash
stat -c '%U:%G %a %n' /etc/index-paper/*.env
stat -c '%U:%G %a %n' /run/index-paper /var/lib/index-paper
systemctl show index-paper.service -p User -p Group -p EnvironmentFiles
sudo -u indexpaper test -r /etc/index-paper/runner.env
```

Expected:

- Django cannot read control-agent HMAC keys or market-data credentials.
- Feed service holds only market-data credentials.
- Runner has no order credentials, no Telegram token, no ST credentials.
- PAPER control cannot stop/start ST services.
- `index-paper.service` cannot write ST data or service sockets.

## 5. Notifications

Run only with a non-production fake provider or test chat:

```bash
python manage.py dispatch_notification_outbox --limit 5
```

Verify success, retryable, permanent, 429, uncertain and duplicate-outbox cases
using the automated tests first. Do not use the production bot token.

## 6. Acceptance evidence

Capture:

- command lines and exit codes,
- systemd `status`/`show` output,
- runtime status JSON,
- telemetry event excerpts,
- `ps`/`pstree` before/after,
- audit rows,
- test output,
- confirmation that no VPS, broker order or production Telegram message was
  used.

Only after these run on Linux may the Linux gates be marked passed.
