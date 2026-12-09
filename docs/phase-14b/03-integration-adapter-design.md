# 03 — Integration Adapter Design

## 1. Problem

ShareMarket needs ST runtime facts without importing ST code, reading its token, or risking any
mutation of live trading state. The adapter is therefore a **separate, read-only collector process**
with its own credentials and a one-way data path.

## 2. Options evaluated

| Option | Security | Reliability | Performance | Complexity | Isolation | Failure handling | Deployment |
|---|---|---|---|---|---|---|---|
| A. Read-only local HTTP API inside ST host | Medium (needs auth, SSRF/port risk) | Medium | High | Medium | Low (same process) | Ties API life to ST | New service on ST host |
| B. Unix domain socket served by a separate collector | **High** (no TCP exposure) | High | High | Medium | **High** | Independent of ST | Socket perms + systemd |
| C. Read-only snapshot files + atomic publish + Django pull | High | **High** (works when Django down) | Good (poll) | **Low** | High | Spool survives outages | Simple, no open port |
| D. Dedicated integration process with push (mTLS) | High | High | High | Medium-High | High | Retry/buffer needed | TLS/mTLS ops |
| E. Shared DB / shared volume direct read | Low | Medium | High | Low | **Low** | Couples schemas | Risk of accidental writes |

Option A is rejected: an HTTP server in the ST host increases attack surface and tends to creep into
command endpoints; process coupling makes ST availability a dashboard concern.

## 3. Recommendation

**Option C, with Option D as the transport upgrade path.**

- A dedicated collector process (`st-integration-adapter`) runs as a **separate system user** with
  read-only access to a narrow allowlist of ST files and write access only to its own spool
  directory.
- It writes versioned, hashed snapshots atomically (`tmp` + `fsync` + `os.replace`) with a monotonic
  sequence and UTC capture timestamp.
- Django ingests by reading the spool (local host) or receiving a push over mTLS (separate host).
  Start with pull; add push only if hosts separate.

Why: no inbound network surface on the ST host, no import coupling, deterministic files that survive
Django/Redis outages, trivial rollback (stop the adapter), and no new broker access.

## 4. Collector design

```
st-integration-adapter (systemd, user: st-integration)
  loop every N seconds (default 5s, configurable)
    1. stat each allowlisted file (size, mtime)
    2. if unchanged → skip (cheap)
    3. read with O_RDONLY, size cap, JSON parse cap
    4. validate + normalize (schema version)
    5. build snapshot {schema_version, sequence, captured_at_utc,
                       source_files[{path_basename, sha256, mtime, size}],
                       trading_date, service:{…}, positions:[…], locks:{…},
                       orders_seen:[…]}
    6. compute snapshot_sha256
    7. write snapshot-<seq>.json.tmp → fsync → rename to snapshot-<seq>.json
    8. update latest.json atomically (pointer + hash)
    9. prune snapshots beyond retention (default 7 days / 500 files)
```

**Allowlisted inputs (read-only):** `tool_positions_today.json`, `broker_duplicate_today.json`,
`closed_trades_today.json`, `ip_state.json` (non-secret fields only), and a **count-only** existence
probe of `daily_entry_lock.sqlite3` (never open/write; optionally `PRAGMA`-free metadata only).

**Explicitly excluded:** `tokens/access_token.json`, `.env`, `config.py`, logs containing tokens,
`auth_scanner.lock` contents (name/age may be used for liveness).

## 5. Snapshot contract (v1)

```json
{
  "schema_version": "1.0",
  "snapshot_id": "uuid4",
  "sequence": 1024,
  "captured_at_utc": "2026-11-29T04:15:03Z",
  "trading_date": "2026-11-29",
  "source_files": [
    {"name": "tool_positions_today.json", "sha256": "…", "mtime_utc": "…", "size": 2311}
  ],
  "service": {
    "st_service_active": true,
    "session_service_active": true,
    "session_timer_active": true,
    "last_log_mtime_utc": "…",
    "process_running": true
  },
  "locks": {
    "daily_entry_db_present": true,
    "daily_entry_symbols": ["…"],
    "duplicate_guard_symbols": ["…"]
  },
  "positions": [
    {
      "symbol": "NSE:XYZ",
      "side": "LONG",
      "qty": 100,
      "filled_entry_qty": 100,
      "remaining_qty": 50,
      "avg_entry_price": "101.25",
      "strategy_sl": "99.10",
      "target1": "103.00",
      "target2": "106.00",
      "t1_done": true,
      "partial_exit_qty": 50,
      "broker_order_id": "…",
      "broker_sl_order_id": "…",
      "protection_state": "PROTECTED",
      "broker_status": "COMPLETE",
      "updated_at_utc": "…"
    }
  ],
  "degraded": {
    "missing_remaining_qty": false,
    "unparsed_files": [],
    "notes": []
  }
}
```

Rules: never substitute requested quantity for a missing fill; omit (`null`) unknown values rather
than sending 0; every position carries provenance (`strategy_state` vs `broker_verified`).

## 6. Transport and authentication

- **Pull (initial):** Django reads `latest.json` from a shared read-only mount; verifies hash and
  schema before ingest.
- **Push (future/separate host):** mTLS client certificate + HMAC over body + timestamp; replay
  window ±300 s; reject unknown certificate; constant-time compare.
- No snapshot ever carries a token, password, API key, or account number.

## 7. Failure behavior

| Condition | Adapter behavior |
|---|---|
| ST file missing | Snapshot with `missing` flag; never fabricate positions |
| File unparsable | Include in `unparsed_files`; keep last good for that source |
| File shrinking unexpectedly | Emit `suspicious_shrink` note; require Django review |
| Spool full / disk low | Stop writing, log, set health DEGRADED |
| Clock skew | Emit `captured_at_utc` and host monotonic sequence |

## 8. Deployment requirements

- Dedicated user `st-integration`, read-only ACLs via group membership on the ST directory.
- `systemd` unit with `ProtectSystem=strict`, `ReadOnlyPaths=/home/trader/STdailytouchzerodha`,
  `ReadWritePaths=/var/lib/st-integration`, `NoNewPrivileges=true`, `PrivateTmp=true`.
- Own log; no ST log writes.
- No network egress required in pull mode.

## 9. Testing

- Unit: parser, redaction, schema, atomic write, pruning, hash.
- Property: hostile/malformed JSON never crashes the loop.
- Integration: adapter + Django ingest with truncated/stale/duplicated snapshots.
- Security: adapter cannot open the token file (permission test); no secrets in output.

## 10. Rejected alternatives (recorded)

Creating a second scanner, importing ST modules, sharing the ST SQLite lock DB directly, or adding
an HTTP command API would each violate execution-authority isolation.
