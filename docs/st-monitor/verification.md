# Verification record (Windows local)

Date: 2026-12-11. This record contains only commands that were actually run on
the local Windows workspace. It does not claim Linux, VPS or live validation.

## Repository state

```text
ShareMarket HEAD  e34e62c64e221beead0f62a165e48c96f8761152
ST HEAD           1025c995611ece7e01f67c8edd0bd400fbc5dd6b
```

Working tree after implementation:

- ST: `order_manager.py` and `scanner_FNO_reclaim_live-1min.py` modified.
- ShareMarket: backend/frontend additions plus the nested ST pointer shown as
  modified by the parent repository.
- Nothing was staged, committed or pushed by this work.
- The five pre-existing staged ST files still match the Phase 0 manifest
  byte-for-byte (SHA-256 below).

## Tests and builds

```text
ST telemetry isolated suite
Ran 35 tests in 3.432s
OK (skipped=1: POSIX permission test skipped on Windows)
```

```text
Django monitor/ingestion tests
Ran 15 tests in 0.813s
OK
```

```text
Django integration app suite (earlier full pass, before the final
health-lag/API additions; the affected monitor file was re-run above)
Ran 143 tests in 39.987s
OK
```

```text
python manage.py check
System check identified no issues (0 silenced)

python manage.py makemigrations --check --dry-run
No changes detected
```

```text
npm run typecheck
TYPECHECK_EXIT=0

npm run build
built in 1.83s
BUILD_EXIT=0
```

## End-to-end synthetic ingestion

A synthetic spool with `ENTRY_FILLED`, `EXIT_FILLED` (50 @ 100 -> 50 @ 110)
and `HEARTBEAT` was ingested with the real management command:

```text
processed=3 duplicates=0 quarantined=0 offset=1737/1737
events 3 execs 2 states 1
pnl 500.00000000
```

This validates Decimal realised P&L and the event -> execution path. The rows
were deleted from the local development database afterwards.

## Real hook writer test

With `ST_TELEMETRY_ENABLED=1` and a temporary spool, the actual OrderManager
module was imported with stubbed broker/config modules, then
`order_manager._emit_telemetry("ENTRY_FILLED", ...)` was called. It produced a
valid JSONL record with `source=st_order_manager`, `provenance=broker_confirmed`
and `filled_quantity` as a string. `flush()` and `shutdown()` both returned
`True`.

Disabled-mode import also succeeded and emitted nothing.

## Modified file hashes

```text
52950CEF16A7F6001E0AD4CB7345B69983C81516789C12E62BA81964AB6CC1D7  scanner_FNO_reclaim_live-1min.py
19325BE5970BFB1DAABBA52A6E531E7020DCA70B42D6C25EF45B4D659FFD2178  order_manager.py
1A2A0650364AE509F6A2390C60095AE15B63BC22082185133C8098D9379F70E0  st_telemetry.py
F523D343B7EB5A3FF393047D0193E9D9AAF172A885C30468F3B1925CB918F26B  tests/test_st_telemetry_isolated.py
```

Phase 0 baseline hashes for the two trading files were
`A9A40BE8…6C35` and `D5EA8132…9148`; the new hashes differ because the hooks
were added. The original files remain in
`C:\Users\activ\sharemarket-backups\st-telemetry\20261210-235256\`.

Staged-file hashes match the manifest:

```text
709A1F1B…0D76  .commandcode/taste/taste.md
45ECB7B7…2E3E  tests/test_exit_trade_actual_fills_isolated.py
E4A94B14…67E1  tests/test_pnl_alert_calculations_isolated.py
F65D8733…661A  tests/test_scanner_critical_protection_isolated.py
0690D027…6644  tests/test_sl_limit_pricing_isolated.py
```

## Not validated / known gaps

- **Linux runtime and POSIX permissions:** NOT VALIDATED. WSL is unavailable on
  this machine and no Linux host was contacted.
- **Python 3.8 runtime:** NOT VALIDATED. The telemetry module has a 3.8 syntax
  test, but the available runtime here is Python 3.15.2.
- **Scanner import:** cannot be import-tested locally because the backend venv
  lacks the ST runtime dependencies (`requests`, `pandas`, Kite SDK). Both
  trading files were syntax-compiled; the hooks are wrapped in `try/except`.
- **OrderManager full import:** passed only with stubbed `config`/`auth`
  modules, not against the live broker object.
- **Real ST service:** not started, restarted or contacted.
- **Actual historical CSV:** not available locally; import was validated on a
  synthetic schema-identical fixture only.
- **Browser visual QA of `/live/st-monitor`:** performed against the local Vite
  dev server at 1440px light, 1440px dark and 390px light. Screenshots are in
  `docs/st-monitor/screenshots/`. The mobile pass found page-level horizontal
  overflow from the wide tables; `overflow-x-hidden` was added to the page
  wrapper while table containers keep their own horizontal scrolling.
- **Authenticated push ingestion endpoint:** not implemented; ingestion is the
  locked management command over the JSONL spool.
- **SL modification confirmation:** ST emits `STOPLOSS_MODIFICATION_REQUESTED`
  and failures. It does not emit a confirmed-modification event because the
  existing modification path does not perform a per-modification broker
  verification.
