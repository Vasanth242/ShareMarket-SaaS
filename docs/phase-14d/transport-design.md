# ST Integration Adapter — Transport Design

## Chosen transport: restricted local filesystem spool (pull)

Adapter writes atomically to `/var/lib/st-integration/`; Django reads it. Chosen because:

- **Zero network surface** on the ST host (no listening port).
- **Survives Django outage** — the adapter keeps publishing; Django reads the latest on recovery.
- **Survives adapter outage** — Django detects staleness via `latest.json` age.
- **Simplest to secure**: one directory ACL, no TLS/mTLS certificates, no auth server.
- Fits the constrained Ubuntu server (no extra daemon beyond a short-lived timer).

## Rejected alternatives

| Option | Why rejected |
|---|---|
| HTTP endpoint inside ST host | Opens a port on the trading host; invites command endpoints; couples lifecycles |
| Unix socket **served by adapter** | Requires a long-lived listener and client library on the Django side; more surface than a file |
| Push with mTLS to Django | Needed only if hosts are split; adds certificates and TLS ops. Keep as the upgrade path. |
| Direct SQLite/file read by Django | Django would need ST directory access and risk lock contention |

## Publication protocol

1. `next_sequence()` scans the spool for `snapshot-<seq>.json` and returns highest + 1.
2. Payload is serialized with sorted keys.
3. Written to `.snapshot-<seq>.json.tmp`, `flush()` + `fsync()`.
4. `os.replace()` to `snapshot-<seq>.json` (atomic on POSIX).
5. `latest.json` written the same way with `{sequence, snapshot_id, payload_sha256, file, ...}`.
6. Old snapshots pruned to the retention limit (default 500).

Consumers read `latest.json`, then the referenced file, and verify that `snapshot_id` and
`sequence` match before ingest. A partially written file is therefore never referenced.

## Django side

- `apps.integration.adapter_bridge.load_latest()` — reads pointer + payload, cross-checks ids.
- `ingest_latest()` — rejects non-`LIVE`/non-ST payloads, forwards to `ingest_snapshot`.
- `python manage.py ingest_st_snapshot --spool <dir>` — controlled manual/cron invocation.
- `ST_INTEGRATION_SPOOL_DIR` setting (default `/var/lib/st-integration`).

## Scheduling

- systemd timer every 5 s (or 15 s) runs `collect --once`; the process exits immediately.
- No long-lived thread, no in-memory state, no interference with ST.
- On the Django side, ingest can run from the same timer, from a cron job, or (later) from Celery.

## Failure behaviour

| Condition | Result |
|---|---|
| ST file missing | Snapshot still published; that source listed in `degraded` |
| ST file mid-write | ST writes atomically, so the previous complete file is read |
| Spool unwritable | Adapter exits code 2; no partial snapshot referenced |
| Django down | Adapter continues; `latest.json` simply gets newer |
| Adapter down | `latest.json` ages; Django reports `STALE` after 30 s, `STALE` at >90 s |
| Clock skew | `captured_at_utc` comes from the adapter; >5 min future is rejected by ingest |
