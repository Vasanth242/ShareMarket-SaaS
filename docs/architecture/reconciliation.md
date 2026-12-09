# Paper Reconciliation (Phase 13)

## Purpose

Read-only comparison of plugin-owned strategy state with the central paper portfolio ledger. It
detects divergence for investigation; it does not create trades, invent fills or modify strategy
state.

## Inputs

- ST state: `st/engine` → `live_trades[instrument].remaining_qty`.
- Index state: `index/engine` → `active_position.quantity`.
- Ledger: open quantities derived from filled/partially filled paper orders per instance/instrument.

## Output

`GET /api/v1/portfolio/reconciliation/` and
`python manage.py reconcile_paper [--user email]` return:

```json
{
  "ok": false,
  "instances_checked": 2,
  "discrepancies": [
    {
      "type": "QUANTITY_MISMATCH",
      "strategy_slug": "index-avg",
      "plugin_id": "index-avg",
      "instance_id": "...",
      "instance_name": "...",
      "instrument_id": "NFO:...",
      "state_quantity": "40",
      "ledger_quantity": "50"
    }
  ],
  "note": "Read-only comparison; no fills or strategy state were changed."
}
```

Types: `STATE_MISSING` (ledger has a position, state does not), `LEDGER_MISSING` (state has a
position, ledger does not), `QUANTITY_MISMATCH`.

## Boundaries

- No automatic correction.
- No duplicate orders or synthetic fills.
- Historical financial records/audit are untouched.
- Automated correction would require a separate architecture/approval.
- Frontend Active Trades shows reconciliation status/discrepancies.
