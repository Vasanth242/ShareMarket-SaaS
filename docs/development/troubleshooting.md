# Troubleshooting

## Common issues (to expand during implementation)

### Worker won't start
- Check DB lease/unique constraint (duplicate active instance).
- Verify broker connection state and config validity.
- Inspect supervisor logs + `StrategyWorker` heartbeat.

### Heartbeats missing / worker marked FAILED
- Check process actually running; CPU/memory.
- SQLite write contention → reduce write frequency or migrate to Postgres.

### Celery not processing on Windows
- Use `--pool=threads` (or `solo`); prefork is unsupported on Windows.
- Verify Redis is running (native/Memurai/WSL).

### Broker auth fails
- Reauthorize connection; check token expiry; verify `ENCRYPTION_KEY` matches stored creds.
- Never log tokens; check adapter error taxonomy for `AUTH` vs `NETWORK`.

### Live order blocked
- Expected if `LIVE_TRADING_ENABLED=false` or user lacks `LiveTradingAuthorization`.
- This is by design (safety). Do not "work around" by disabling checks.

### Frontend can't reach API
- Check CORS origins, proxy config, access-token refresh flow.

### Migration errors
- Apply migrations in order; verify DB backup before destructive changes.
