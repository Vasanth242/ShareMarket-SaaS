# Background Processing (Phase 2 decision)

Implementation status: **interfaces only, deferred execution** (ADR-0014).

## Current state
| Concern | Phase 2 status |
|---|---|
| Task queue abstraction | `apps.jobs.interfaces.TaskQueue` |
| Backends | `NullTaskQueue` (default), `InlineTaskQueue` (tests/dev) |
| Registry | `apps.jobs.registry` (decorator-based) |
| Selection | `BACKGROUND_TASK_BACKEND = null \| inline` |
| Strategy worker supervision | `WorkerSupervisor` contract + `DisabledSupervisor` |
| Redis / Celery | **not installed / not required** |
| Strategy execution | **not implemented** |

## Evaluation (for future adoption)
| Factor | Notes |
|---|---|
| Windows | Celery needs `--pool=threads`/`solo`; prefork unsupported. Redis needs Memurai/WSL. |
| Linux | `prefork` supported; Redis native. |
| SQLite | Single writer; keep background writes low or migrate to Postgres. |
| Postgres | Enables higher-concurrency workers; documented migration path. |
| Docker | Provide separate services; not yet available in dev env. |
| Lifecycle/recovery | Supervisor must validate state before resuming anything; never auto-resume live. |

## Adoption path (future phase)
1. Add `CeleryTaskQueue` implementing `TaskQueue` (no caller changes).
2. Add Redis + Celery services (per-OS pool config).
3. Implement a real `WorkerSupervisor` (subprocess + signals, cross-platform) behind the contract.
4. Validate on Windows and Linux; update the compatibility matrix.

No strategy execution or trading occurs until the relevant later phases.
