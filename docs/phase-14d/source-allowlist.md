# ST Integration Adapter — Source Allowlist

The adapter reads the **narrowest sufficient** set of ST runtime files, read-only, and nothing else.

## Allowed

| File | Used for | Notes |
|---|---|---|
| `tool_positions_today.json` | positions | **Primary source.** Written atomically by ST (`tmp` + `os.replace`). |
| `broker_duplicate_today.json` | duplicate-guard symbol count | Symbols only; never mutated |
| `closed_trades_today.json` | closed-trade count | Count only |
| `ip_state.json` | non-secret diagnostics (`ip_match`, `last_checked`, `last_update_status`, `last_error`) | Explicit field allowlist |

## Permanently denied

| Path | Reason |
|---|---|
| `tokens/access_token.json` | Credential. Adapter has no read permission and the name is blocked in code. |
| `.env` | Secrets |
| `config.py`, `trading_config.py` | Contains credentials/live flags; importing or reading is prohibited |
| `auth.py`, `order_manager.py`, `scanner_*.py` | Import-time side effects; never read or imported |
| `daily_entry_lock.sqlite3` | Actively written by ST; opening it risks lock contention. **Not read.** |

## Why `daily_entry_lock.sqlite3` is excluded

ST holds this SQLite file open while trading. Even a read-only `sqlite3` connection can create WAL/
shm files or take locks and interfere with order placement. The adapter therefore does **not** read
it. The duplicate-guard JSON already exposes symbol-level entry reservations, which is sufficient
for visibility.

## Verification tests

- `test_token_path_is_denied` — `config.source_path("access_token.json")` raises `PermissionError`.
- `test_unlisted_source_denied` — arbitrary paths are rejected.
- `test_no_write_outside_spool` — publishing writes only under the spool directory.
