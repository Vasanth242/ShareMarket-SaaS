# ADR-0014 — Background processing deferred (interface-first)

**Status:** Accepted (Phase 2)

## Context
Phase 2 must not make Redis/Celery mandatory. Cross-platform behavior differs sharply:
- Celery **prefork** is not supported on Windows; it requires `--pool=threads`/`solo` there.
- Redis on Windows needs a native build, Memurai, or WSL.
- SQLite has single-writer semantics; heavy background writes contend.
- Docker is not installed in the current environment.

## Decision
1. **Do not install or require Redis/Celery in Phase 2.**
2. Establish a backend-agnostic seam:
   - `apps.jobs.interfaces.TaskQueue` (abstract: `enqueue`, `healthy`, `name`).
   - `apps.jobs.backends`: `NullTaskQueue` (default — accepts/drops) and `InlineTaskQueue`
     (synchronous, tests/dev). Selection via `BACKGROUND_TASK_BACKEND` (`null`|`inline`).
   - `apps.jobs.registry`: task registration, backend-agnostic.
3. Establish strategy worker supervision **contracts only**:
   - `apps.strategy_runtime.contracts.WorkerSupervisor` + `WorkerStatus`.
   - `DisabledSupervisor` (no processes; logs intent).
4. A future `CeleryTaskQueue` and a real process supervisor implement the same interfaces — callers
   are unaffected. Adoption does not require re-architecting.

## Consequences
- Zero background infrastructure needed to run Phase 2.
- No coupling to an alternative that would impede Celery adoption later.
- Documented OS/pool differences to validate in Phase 11.
