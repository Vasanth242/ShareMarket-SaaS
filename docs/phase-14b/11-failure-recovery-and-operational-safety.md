# 11 — Failure Recovery and Operational Safety

Default posture: **read-only, no automatic repair, no broker action**. Any uncertainty raises a
status/alert and requires a human.

## 1. Scenario matrix

| # | Scenario | Detection | State transition | User-visible | Alert | Recovery | Manual | Broker action |
|---|---|---|---|---|---|---|---|---|
| 1 | ST crashes with open position | Heartbeat stops; snapshot stale | positions → STALE | ST DOWN banner; positions stale | Critical | Restart ST by operator; new snapshot | Yes | None from platform |
| 2 | Django restarts | Health probe; process start | ingest resumes | brief 502/loading | Info | Re-read latest snapshot; verify sequence | No | None |
| 3 | Redis unavailable (future) | Job queue health | scheduled jobs delayed | "Reconciliation delayed" | Warn | Retry; on-demand runs continue | No | None |
| 4 | Snapshot publication fails | Adapter health; no new seq | integration → DEGRADED | Last snapshot age grows | Warn | Fix disk/permissions; restart adapter | Yes | None |
| 5 | Snapshot stale | age > 3 intervals | freshness → STALE | Stale labels + timestamps | Warn | Restore adapter/ST | Yes | None |
| 6 | Broker ack lost | Order present, no ledger ack | order → UNCERTAIN | EXIT/ENTRY_UNCERTAIN | Critical | Reconcile via broker read; never resubmit | Yes | Read-only |
| 7 | Exit partially fills | Filled < requested | position PENDING | remaining recalculated from confirmed fill | Warn | Next snapshot/reconcile | No | None |
| 8 | SL modification fails | Verification state FAILED | protection → UNPROTECTED | UNPROTECTED banner | Critical | Operator/S T handles; platform observes | Yes | ST only |
| 9 | SL cancellation uncertain | Cancel requested, unconfirmed | UNPROTECTED/CANCEL_UNCERTAIN | MANUAL_REVIEW_REQUIRED | Critical | Broker read verification | Yes | Read-only |
| 10 | Position JSON stale/corrupt | schema/hash/mtime checks | last good retained; issue raised | Data may be stale | Warn | Adapter retry; ST operator | Yes | None |
| 11 | Postgres unavailable | Connection errors | API 503; ingest paused | Service unavailable | Critical | Restore DB; replay from spool | Yes | None |
| 12 | Two workers same event | Unique event_key conflict | second no-op | none | Info | idempotent handler | No | None |
| 13 | Duplicate snapshot | same seq+hash | no-op | none | none | none | No | None |
| 14 | Adapter stops | heartbeat missing | INTEGRATION_DOWN | adapter down banner | Warn | restart unit | Yes | None |
| 15 | Trading day changes with unresolved positions | trading_date differs; open positions exist | positions carried forward as UNRESOLVED | explicit day-rollover warning | Critical | reconcile before next session | Yes | None |

## 2. Explicit prohibitions

- No automatic order resubmission, cancellation, SL replacement, or recovery invocation.
- No invocation of ST `restore_tool_order()`.
- No writing to ST runtime files.
- No treating a missing broker confirmation as success.
- No "repair" that changes quantity or price without broker evidence.

## 3. Alert severity

Critical → page/Telegram-equivalent (ST-owned currently); platform records and surfaces. Warn →
dashboard banner. Info → audit only.

## 4. Recovery ordering

1. Restore data plane (DB) → 2. restore adapter → 3. ingest latest → 4. reconcile →
5. human review of unresolved issues → 6. only then consider operational changes (outside
ShareMarket).

## 5. Residual limits

Platform cannot prevent ST from acting; it can only observe and alert. Cutover (14F) is where
authority changes, and that requires separate approval.
