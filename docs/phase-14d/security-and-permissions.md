# ST Integration Adapter — Security & Permissions

## Trust boundary

```
ST process (owner: trader)          Adapter (owner: st-integration)        Django (owner: sharemarket)
  writes state files  ──read-only──►  writes spool  ──read-only──────────►  ingest_snapshot
```

- The adapter is a **separate OS user** with read-only access to a narrow path.
- The adapter has **no network egress** in pull mode and **no broker credentials**.
- Django never mounts the ST directory; it reads only the adapter spool.

## File permissions (deployment target)

```text
/home/trader/STdailytouchzerodha/                  750  trader:trader
  tool_positions_today.json                        640  trader:st-read
  broker_duplicate_today.json                      640  trader:st-read
  closed_trades_today.json                         640  trader:st-read
  ip_state.json                                    640  trader:st-read
  tokens/                                          700  trader:trader     (adapter has no access)
  daily_entry_lock.sqlite3                         600  trader:trader

/var/lib/st-integration/                           750  st-integration:st-integration
```

`st-integration` belongs to group `st-read`; it has no execute or write permission on the ST
directory. These are **documents/instructions only** — nothing was changed on any server.

## Controls

| Control | Implementation |
|---|---|
| No imports of ST | Adapter imports only stdlib + its own modules |
| No token access | Path blocked in `config.source_path`; OS permissions deny it |
| No broker calls | No HTTP/Kite code exists in the adapter |
| No ST writes | `O_RDONLY` only; all writes target the spool |
| No partial reads consumed | `tmp` + `flush` + `fsync` + `os.replace`; Django verifies the pointer/hash |
| Size limits | 2 MB default per source; 1 MB snapshot cap in ingest |
| Integrity | Canonical SHA-256 published in `latest.json`; snapshot id/sequence cross-checked |
| Replay resistance | Monotonic sequence + duplicate-id/sequence rejection |
| Secret leakage | No tokens read, so none can leak; `ip_state` is field-allowlisted |
| Least privilege service | systemd hardening directives below |

## systemd hardening (adapter, to be added at deployment time only)

```ini
[Service]
User=st-integration
Group=st-integration
ExecStart=/opt/sharemarket/.venv/bin/python -m integration_adapter.collect --once
ReadOnlyPaths=/home/trader/STdailytouchzerodha
ReadWritePaths=/var/lib/st-integration
ProtectSystem=strict
ProtectHome=read-only
PrivateTmp=true
NoNewPrivileges=true
PrivateDevices=true
ProtectKernelTunables=true
RestrictAddressFamilies=AF_UNIX
```

`RestrictAddressFamilies=AF_UNIX` enforces that the adapter cannot open network sockets.

## Residual risks

- Root compromise on the host defeats file permissions.
- The adapter cannot authenticate file authorship; it trusts the filesystem ACL and ST's atomic
  write pattern.
- No encryption at rest for the spool; it contains no credentials and is world-inaccessible.
- The adapter cannot verify broker SL protection — it reports `UNKNOWN`, never `PROTECTED`.
