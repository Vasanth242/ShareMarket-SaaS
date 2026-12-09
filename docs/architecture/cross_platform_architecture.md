# Cross-Platform Architecture

Cross-platform support is a **core requirement**, not an afterthought. Target: Windows 10/11 and
modern Linux (Ubuntu). Every claim below marked **(unvalidated)** requires Phase 11 testing on both
OSes before being asserted as compatible.

## Rules (enforced in code review)
- Paths via `pathlib` / `os.path`; **no** drive letters, no hardcoded `/` or `\`, no hardcoded CWD.
- Configuration via environment variables / settings, never OS-specific constants.
- **No** shell invocation inside business logic; subprocess only with explicit argv lists (no
  `shell=True`).
- No reliance on OS process APIs beyond `subprocess` + portable signals.
- No cron / Windows Task Scheduler for application-critical execution.

## Strategy worker supervisor (`strategy_runtime`)
Requirements:
- Start / stop / restart / monitor workers.
- Heartbeat + crash detection (missed heartbeat → `FAILED`).
- Duplicate prevention (DB lease + unique active constraint).
- Graceful shutdown: request stop → plugin `on_stop` → terminate → kill after timeout.
- Startup recovery: mark orphaned workers; **never** auto-resume live execution without validating
  broker state, orders, positions, authorization (Rule 21).
- Application shutdown propagates to all workers.

Implementation notes:
- Cross-platform process spawn via `subprocess.Popen([...])` or `multiprocessing` with `spawn`
  start method (Windows-safe).
- Signal handling: Linux `SIGTERM`; Windows `CTRL_BREAK_EVENT` / `terminate()`. Abstraction wraps the
  difference.
- Heartbeats written to DB (short interval, low write volume for SQLite).

## Background processing
- Redis + Celery for ancillary async jobs (notifications, reconciliation sweeps, expiry).
- **Windows caveat:** Celery prefork is unsupported on Windows → run with `--pool=threads` (or
  `solo`) on Windows, `prefork` on Linux. Documented; **not** relied on for strategy execution.
- Redis on Windows: use native build/WSL or Memurai; documented in deployment.
- **Docker is not installed in the current dev environment** (verified). Docker deployment is
  documented but **unvalidated** here.

## OS-specific components abstraction
| Concern | Abstraction |
|---|---|
| Filesystem paths | `pathlib.Path`, settings-driven base dirs |
| Process lifecycle | `runtime/process.py` (Popen + signals) |
| Service management | docs only; app does not depend on it |
| Env config | `django-environ` style `.env` |
| Log paths | settings (`LOG_DIR`) |

## Diagram F — Worker lifecycle

```mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> RUNNING: init + on_start ok
    STARTING --> FAILED: init error
    RUNNING --> PAUSED: pause request
    PAUSED --> RUNNING: resume
    RUNNING --> STOPPING: stop request
    STOPPING --> STOPPED: on_stop + exit
    RUNNING --> FAILED: crash / heartbeat missed
    FAILED --> RECOVERING: supervisor restart (validated)
    RECOVERING --> RUNNING: safe to resume
    RECOVERING --> STOPPED: unsafe (live) → manual
    STOPPED --> [*]
```

## Compatibility matrix (to be completed in Phase 11)
| Area | Windows | Linux | Status |
|---|---|---|---|
| Python 3.15 / Django | pending | pending | unvalidated |
| Node 26 / Vite build | pending | pending | unvalidated |
| SQLite WAL | pending | pending | unvalidated |
| Celery pool config | threads | prefork | design |
| Redis | native/WSL | native | unvalidated |
| Process supervisor signals | terminate/CTRL_BREAK | SIGTERM | design |
| Docker | n/a (not installed) | pending | unvalidated |
| Deployment scripts | pending | pending | unvalidated |
