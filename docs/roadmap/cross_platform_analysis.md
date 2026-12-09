# Cross-Platform Compatibility Analysis

**Status: design-level. Nothing here is validated until Phase 11 runs on both OSes.** Items marked
*unvalidated* are claims pending test evidence (Rule 10).

## Matrix
| Area | Windows | Linux | Evidence |
|---|---|---|---|
| Python runtime | 3.15.2 observed | *unvalidated* | versions captured |
| Django / DRF | *unvalidated* | *unvalidated* | pin supported Python in Phase 2 |
| Node / Vite build | v26.13.1 observed | *unvalidated* | prototype builds |
| SQLite WAL | *unvalidated* | *unvalidated* | design |
| Celery pool | threads | prefork | design (ADR-0002) |
| Redis | native/Memurai/WSL *unvalidated* | native *unvalidated* | design |
| Process supervisor | terminate/CTRL_BREAK | SIGTERM | design (ADR-0002) |
| Paths (pathlib) | design | design | code standard |
| Docker | not installed | *unvalidated* | verified absent here |
| Service mgmt | NSSM/Task (optional) | systemd | docs only; app independent |
| Backups | design | design | docs |

## Design commitments
- `pathlib`/env paths; no hardcoded OS paths or shell in logic.
- `subprocess` with explicit argv (no `shell=True`).
- Per-OS signal abstraction in `runtime/process.py`.
- No cron/Task Scheduler for critical execution.

## Validation plan (Phase 11)
1. CI matrix Windows + Linux: install, lint, backend tests, frontend build/tests.
2. Run supervisor start/stop/crash/restart on both OSes.
3. DB concurrency smoke test; document SQLite limits.
4. Celery pool behavior per OS.
5. Deployment steps executed and recorded.

## Known limitations now
- Docker not installed in dev environment → Docker path unvalidated.
- Python 3.15 may exceed supported range for pinned Django → Phase 2 will pin supported interpreter.
- No strategy source yet → regression validation blocked.
