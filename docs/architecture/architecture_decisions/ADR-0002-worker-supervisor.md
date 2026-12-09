# ADR-0002 — DB-coordinated worker supervisor; Celery only for ancillary jobs

**Status:** Accepted

## Context
Celery prefork is not supported on Windows; strategy execution needs deterministic, cross-platform
lifecycle control and duplicate prevention. No reliance on cron/Task Scheduler is permitted.

## Decision
Implement a `strategy_runtime` supervisor using `subprocess`/`multiprocessing` (spawn) that manages
worker processes, heartbeats, leases, restart and graceful shutdown. Use Celery + Redis only for
ancillary async jobs (notifications, reconciliation sweeps, subscription expiry), with
`--pool=threads` on Windows and `prefork` on Linux.

## Consequences
- Critical scheduling is OS-portable and testable on both platforms.
- We own process lifecycle logic (more code, but predictable).
- Redis/Windows and Celery pool differences must be documented and validated.
