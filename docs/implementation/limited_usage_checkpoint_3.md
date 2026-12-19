# Limited-Usage Checkpoint 3 — Verification

## Executed

```text
Full backend suite: 660 tests OK
Index Paper:         26 tests OK
Notifications:       23 tests OK
Market data app:     28 tests OK
Kite adapter:         4 tests OK
Market service:       3 tests OK
ST outbox:            2 tests OK
Snapshot ledger:      1 test OK
Control agent:        7 tests OK
Reconciliation:       2 tests OK
Original adapter:    11 tests OK
Frontend typecheck:  exit 0
Frontend build:      exit 0
Migration check:     No changes detected
git diff --check:    exit 0
```

The full suite was run twice consecutively after the catalogue-availability
guard; both runs passed. One earlier run failed with an order-dependent
`InstanceError` in the coexistence suite; the guard addresses catalogue state,
but CI sharding is still recommended.

## Not executed

- Linux SIGTERM/SIGKILL/child cleanup.
- Real KiteTicker/network feed.
- Real/mock Zerodha order lifecycle.
- Worker restart/orphan recovery.
- VPS migrations/services/deployment.
- Real Telegram delivery.
- Full browser E2E after the latest admin pages.

## Evidence locations

- `docs/implementation/phase_a_source_verification.md`
- `docs/implementation/phase_b_market_data_broker.md`
- `docs/implementation/v5-local-status.md`
- `backend/apps/marketdata/tests/test_kite.py`
- `backend/apps/integration/tests/test_ingest.py`
- `backend/apps/integration/tests/test_st_notifications.py`

**Verification classification: local regression PASS; Linux/production gates remain BLOCKED.**
