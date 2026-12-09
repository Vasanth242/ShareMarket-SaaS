# Backup & Recovery

## What to back up
- Database (SQLite file / Postgres dump) — contains users, subscriptions, configs, trades, orders,
  audit logs.
- Encryption key (`ENCRYPTION_KEY`) — stored **separately** from DB backups; without it broker creds
  are unrecoverable.
- Configuration (`.env`, settings) — secrets handled via secret manager.
- Application state files / logs (as needed for forensics).

## Backup
- **SQLite:** safe copy via `.backup`/WAL checkpoint or stop-write snapshot; automated schedule.
- **Postgres:** `pg_dump` (logical) + periodic base backup.
- Encrypt backups at rest; restrict access; store off-host.
- Retention policy (e.g., daily/weekly/monthly) documented per deployment.

## Recovery
1. Restore DB from backup to a new instance.
2. Restore configuration + encryption key.
3. Run migrations to target version; verify integrity.
4. **Validate broker state before any execution** (orders, positions, reconciliation).
5. Reconcile platform records vs broker snapshot; flag mismatches.
6. Do **not** auto-resume live execution. Require validated state + explicit authorization (Rule 21).
7. Run smoke tests; confirm health endpoints; then re-enable paper trading.

## Failure scenarios
| Scenario | Recovery |
|---|---|
| DB corrupt | restore latest verified backup; verify migrations |
| Lost encryption key | broker creds unrecoverable → users reauthorize |
| Partial order state | reconcile with broker; resolve UNKNOWN orders |
| Worker crash | supervisor restart after state validation |
| Subscription data drift | reconcile entitlements from subscription records |

## Testing
Periodically test restore in a staging environment; record results. Backups are not "verified" until
a restore test passes.
