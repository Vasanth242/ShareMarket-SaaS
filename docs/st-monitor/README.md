# ST Live Monitor — local implementation

ShareMarket observes the external ST Daily Touch application. It does not own,
place, modify, cancel or reconcile any broker order.

## Flow

```text
ST scanner / OrderManager
  -> st_telemetry.safe_emit()            (non-blocking, bounded, default OFF)
  -> st-telemetry-YYYY-MM-DD.jsonl       (0600, append-only spool)
  -> manage.py ingest_st_telemetry       (file lock, committed offsets)
  -> STEvent / STExecution / STPositionSnapshot
  -> /api/v1/integration/st-monitor/*    (authenticated, integration.view)
  -> /live/st-monitor                     (React polling page)
```

## Status labels

| Stage | Status |
|---|---|
| Local code implemented | IMPLEMENTED LOCALLY |
| Windows backend tests | TESTED LOCALLY |
| Windows frontend typecheck/build | TESTED LOCALLY |
| Linux runtime / permissions | NOT VALIDATED |
| Production deployment | NOT DEPLOYED |
| Live monitoring readiness | NOT READY UNTIL DEPLOYMENT + TELEMETRY ENABLED |

## What is intentionally absent

- No order placement, modification or cancellation API.
- No broker credentials or access tokens in ShareMarket or telemetry.
- No ST SQLite database write access, ORM model or migration.
- No synthetic fills. Only `provenance=broker_confirmed` events become
  `STExecution` rows and contribute to verified realised P&L.
- Historical CSV `Day_PnL` is stored as `historical_strategy` metadata only.

See [architecture.md](./architecture.md), [deployment.md](./deployment.md) and
[verification.md](./verification.md).
