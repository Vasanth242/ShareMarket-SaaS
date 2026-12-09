# 10 — Dashboard Specification

All values are read-only projections. **Stale data is never styled as live.** Strategy SL and
broker-verified SL are separate columns. Missing values render `—`, never `0`.

## 1. Overview header

```
┌ ST Service: RUNNING ●  Session: ACTIVE ●  Heartbeat: 3s ago (LIVE) ┐
│ Strategy mode: ST=LIVE(observe)  Index=PAPER   Snapshot seq: 1024  │
│ Positions 2 · Pending orders 1 · Issues 1 · UNPROTECTED 1          │
│ Adapter: RUNNING · Last snapshot 04:15:03Z · Schema 1.0            │
└────────────────────────────────────────────────────────────────────┘
```

Metrics: ST service state, last heartbeat, last successful snapshot, freshness label, execution
mode, active positions, total open quantity, pending orders, unresolved reconciliation issues,
unprotected positions, integration adapter health.

## 2. Position table

| Column | Source | Notes |
|---|---|---|
| Symbol | snapshot | |
| Strategy | instance | |
| Mode | instance | LIVE (observed) / PAPER |
| Side | snapshot | |
| Entry price | broker-confirmed fill preferred | label source |
| Current price | mark (only if fresh) | else `—` |
| Original qty | snapshot | |
| Filled entry qty | broker fills | never requested qty |
| Remaining qty | derived: original − confirmed exits | flags if unknown |
| Target 1 / Target 2 | strategy | |
| Strategy SL | strategy | |
| Broker SL | broker evidence | may be `—` |
| SL order ID | broker | |
| T1 / T2 status | ledger | |
| Position status | state machine | |
| Reconciliation | engine | |
| Freshness | ingest | LIVE/DELAYED/STALE/UNKNOWN |

Row emphasis: unprotected or manual-review rows get a persistent warning marker (not color only).

## 3. Position detail

Sections: summary; entry events; exit events; fills; SL history (strategy vs broker, verification
attempts); target history; remaining quantity calculation; realized P&L (broker-confirmed fills
only); unrealized P&L only with fresh marks (otherwise hidden with reason); reconciliation timeline;
audit trail; raw snapshot reference (admin only).

## 4. Risk panel

Persistent banners for `UNPROTECTED`, `EXIT_UNCERTAIN`, `ENTRY_UNCERTAIN`,
`RECONCILIATION_REQUIRED`, `STALE_DATA`, `DUPLICATE_ORDER_SUSPECTED`, `MANUAL_REVIEW_REQUIRED`.
Each banner shows detected time, affected symbol, and a link to issues. Banners cannot be dismissed
while the condition persists.

## 5. Empty/error states

- No snapshot ever: "Integration not configured/never received" + adapter status.
- ST down: positions list retained but labelled STALE with capture time.
- Adapter down: last snapshot age displayed; no fake updates.
- Postgres down: error panel; no cached impostor data.

## 6. API mapping

| Section | Endpoints |
|---|---|
| Header | `/integration/health/`, `/integration/heartbeat/`, `/reconciliation/summary/`, `/services/health/` |
| Position table | `/positions/` |
| Position detail | `/positions/{id}/`, `/live-orders/`, `/live-fills/`, `/execution-events/` |
| Risk panel | `/risk-events/`, `/reconciliation/issues/` |

## 7. Frontend integration

Add `/live` (observed ST) and reuse `/trades`/`/history` for paper. Existing paper pages stay
unchanged. Paper and live records must be visually and semantically separated; never combined in one
P&L total without explicit grouping.

## 8. Accessibility and clarity

Status uses text + icon + shape, not color alone. Freshness always shown as text with timestamp.
Currency/quantity right-aligned monospace; IST displayed with timezone label.
