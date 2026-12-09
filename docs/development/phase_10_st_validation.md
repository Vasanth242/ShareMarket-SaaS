# Phase 10 — ST Validation Implementation Notes

Phase: 10 (paper-only)
See the full evidence report: `docs/strategy_analysis/phase_10_validation_report.md`.

## What changed

### Engine (`apps/strategy_st/engine.py`)

1. **Reclaim sequencing** — fast-recovery/immediate success now `break`s the candle loop instead of
   returning from `process_reclaim`, so other instruments are still processed.
2. **Entry timing** — `_open_trade(..., entry_ts)` stores the signal candle timestamp; trade
   management filters 1-minute candles from `entry_time` onward (previously it processed the whole
   day, including pre-entry candles).
3. **Entry idempotency** — key is now `...:ENTRY:{trade_date}` (one per symbol per day). A crash
   between order creation and state persistence replays onto the same intent/order.
4. **Exit idempotency** — keys are now `...:{INTENT_TYPE}:{REASON}:{entry_order_id}`, stable across
   steps/restarts.
5. **Exit retry** — `last_managed_1m` advances only after a candle is fully handled. A rejected exit
   is retried on the next step instead of being skipped forever.
6. **Date rollover** — active trades and `last_managed_1m` are preserved when the trade date changes
   (previously cleared). Intentional safety difference; EOD logic still applies.
7. **Error handling** — engine exceptions set instance health `FAIL`, write a scrubbed
   `st.step_error` audit, and raise `StrategyError`; state-persistence failure also marks `FAIL`.
8. **Partial quantity** — computed with `Decimal` instead of float.

### Tests

- `tests/golden_datasets.py` — versioned synthetic datasets (`entry-immediate-01`,
  `exit-t1-t2-01`).
- `tests/test_golden.py` — dataset metadata + entry/exit golden expectations.
- `tests/test_validation.py` — risk rejection, repeated step, crash-before-state-save, restart,
  multi-instance, config boundaries, missing provider/health, immediate-cutoff, reconciliation,
  rejected-exit retry, no-touch.
- `tests/base.py` — `register_scenario()` helper.

### Frontend

`StrategyInstancesPage` banner now states that manual steps run against synthetic fixtures and create
simulated paper orders. No layout changes.

## Commands

```text
backend> python manage.py test apps.strategy_st --settings=config.settings.testing   # 53 OK
backend> python manage.py test --settings=config.settings.testing                    # 354 OK
backend> python manage.py check --settings=config.settings.development               # clean
backend> python manage.py check --settings=config.settings.production                # clean w/ check-only env
backend> python manage.py makemigrations --check --dry-run --settings=config.settings.testing  # no changes
frontend> npm run typecheck                                                          # exit 0
frontend> npm run build                                                              # success
```

Production check needs `DJANGO_SECRET_KEY`, a valid Fernet `BROKER_ENCRYPTION_KEY`, and
`DJANGO_ALLOWED_HOSTS`; it fails closed without them.

## Out of scope / not done

- No daily P&L ledger or daily-loss enforcement (ADR-0023).
- No worker/scheduler; steps remain manual/deterministic.
- No continuous reconciliation daemon, no broker reconciliation.
- No changes to the paper fill model (still optimistic `immediate_full`).
- No live trading, broker connection, real credentials, market data or orders.
- `Index-avg/` not opened; original strategy sources not modified or executed.
