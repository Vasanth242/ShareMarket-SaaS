# Phase 14D — Read-Only ST Integration Adapter

Status: implemented and tested locally on Windows. Nothing deployed. No server, broker, token or ST
process access occurred.

## What was built

### Standalone adapter (no Django, no ST imports, no network)

`integration_adapter/`
| File | Purpose |
|---|---|
| `config.py` | Source allowlist, denied paths, spool/ST dirs, limits |
| `sources.py` | Defensive read-only file reads; missing/corrupt/oversized handling |
| `snapshot.py` | Normalizes ST trade dicts → versioned snapshot (nulls preserved) |
| `publish.py` | Atomic `tmp`+`fsync`+`os.replace`, monotonic sequence, SHA-256, retention pruning |
| `collect.py` | One-shot collection pass (`--once`, `--json`) |
| `tests/test_adapter.py` | 15 tests |

### Django side

| File | Purpose |
|---|---|
| `apps/integration/adapter_bridge.py` | Reads `latest.json` + snapshot, verifies ids, ingests |
| `apps/integration/observability.py` | Read-only status for the LIVE plugin |
| `apps/integration/management/commands/ingest_st_snapshot.py` | Controlled ingest command |
| `apps/strategy_st/external_runtime.py` | LIVE runtime = observation only |
| `apps/strategy_st/dispatch.py` | PAPER → existing engine; LIVE → observation runtime |
| `apps/strategy_st/plugin.py` | Runtime now dispatched by instance mode (no other change) |

## Existing components reused (not duplicated)

- `ingest_snapshot`, `canonical_sha256`, `freshness` from Phase 14C
- `IntegrationSnapshot`, `IntegrationHeartbeat`, `ExternalPosition`
- Existing plugin contract, registry, runtime protocol
- Existing ST paper engine and `parity.py` — untouched

## Data available vs unavailable

ST persists `tool_positions_today.json` with keys `side`, `qty`, `remaining_qty`, `entry`,
`current_sl`, `initial_sl`, `target1`, `target2`, `partial_done`, `broker_order_id`,
`broker_sl_order_id`, `entry_time`.

| Platform field | Source | Value |
|---|---|---|
| `original_qty` | `qty` | reported |
| `remaining_qty` | `remaining_qty` | reported, null if absent |
| `avg_entry_price` | `entry` | reported |
| `strategy_sl` | `current_sl` else `initial_sl` | reported |
| `filled_entry_qty` | — | **null** (ST does not persist it) |
| `broker_verified_sl` | — | **null** (no broker evidence in this phase) |
| `t1_status` | `partial_done` | DONE/PENDING |
| `t2_status` | — | empty (no persisted flag) |
| `protection_state` | `broker_sl_order_id` | `UNKNOWN` if id present, else `UNPROTECTED` |
| `orders` / `events` | — | empty (no ST order ledger) |

## Tests and results

```text
python -m unittest discover -s integration_adapter/tests -t .
Ran 15 tests — OK

python manage.py test apps.strategy_st apps.integration apps.strategy_runtime \
        --settings=config.settings.testing
Ran 101 tests — OK

frontend> npm run typecheck → exit 0
frontend> npm run build     → success
```

Full-suite regression is reported in the completion message below.

## Limitations (explicit)

1. **No broker verification.** `broker_verified_sl` and real order status cannot be populated without
   a broker read path (not authorized in this phase).
2. **No order history.** ST does not persist an order ledger file.
3. **`daily_entry_lock.sqlite3` is not read.** Reading an actively-written SQLite file risks
   interference; duplicate-guard symbols are used instead.
4. **Service liveness is unknown** from files alone; the adapter reports `UNKNOWN`, not "running".
5. **`filled_entry_qty` is always null** — ST does not record confirmed entry fills separately.
6. Windows-tested only; Linux permissions are documented but unexecuted.
7. No dashboard/API yet (Phase 14E/14G).

## Safety confirmation

No Zerodha call, no credentials or tokens read, no orders/SL/cancel, no ST source or systemd change,
no production deployment, no branch operations, no LIVE activation. ShareMarket still rejects LIVE
execution at instance creation, execution and router.
