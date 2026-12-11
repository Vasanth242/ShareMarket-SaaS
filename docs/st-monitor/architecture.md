# Architecture

## Trust boundaries

1. **ST trading process** — the only owner of strategy decisions and broker
   calls. Telemetry hooks are wrapped in `try/except`, use no filesystem or
   network calls, and call `safe_emit()` only.
2. **JSONL spool** — written by the single telemetry writer thread. The spool is
   not in the trading path beyond a non-blocking queue insert. `ST_TELEMETRY_ENABLED`
   defaults to `0`.
3. **ShareMarket ingestion** — reads the spool only. It never opens the ST
   SQLite database, and never asks the broker for anything.
4. **Read APIs** — authenticated and permission-gated by `integration.view`.
   No mutation endpoints exist.

## Event provenance

| Provenance | Meaning |
|---|---|
| `strategy_reported` | scanner state/signal; not a fill |
| `broker_submitted` | broker accepted an order request; not a fill |
| `broker_confirmed` | existing ST code verified a COMPLETE broker result |
| `broker_unverified` | failure/ambiguous state; do not treat as filled |
| `historical_strategy` | CSV import; `Day_PnL` is not verified |

`ENTRY_SUBMITTED` / `EXIT_SUBMITTED` / `STOPLOSS_SUBMITTED` are never treated as
executions. `STOPLOSS_MODIFICATION_REQUESTED` is not a confirmed modification.
Only `ENTRY_FILLED`, `EXIT_FILLED` and `STOPLOSS_PLACED` (verified) carry
broker-confirmed provenance from the hooks.

## Data model

- `STEvent` — immutable event envelope, idempotent on `event_id`.
- `STExecution` — broker-confirmed entry/exit fills; unique `execution_id`.
- `STPositionSnapshot` — latest strategy/broker position state; fields are
  separate, never merged.
- `STIngestionState` — committed byte offset, counters, health per file.
- `STQuarantinedRecord` — malformed line retained for diagnosis.

## Ingestion guarantees

- A cross-process lock (`.ingest.lock`, `O_EXCL`) prevents concurrent readers.
- Only complete newline-terminated lines are consumed; an incomplete tail is
  left for the next run.
- The offset is updated in the same transaction as the event, after the event
  commit. A crash therefore cannot skip an accepted event.
- Malformed records are quarantined and the offset advances so they do not
  block valid events. The original line is retained in the quarantine file and
  `STQuarantinedRecord`.
- The spool is never deleted by ingestion.

## P&L

Verified realised P&L uses Decimal average-cost matching over
`provenance=broker_confirmed` executions. Multiple partial exits consume only
the quantity actually closed. Unmatched exits are reported separately and
never converted into a number. Unrealised P&L is displayed only when a
position snapshot supplies a value, and is labelled strategy-reported.
