# Windows Deployment

Target: Windows 10/11 and supported Windows Server. **Status: planned; not yet validated on this
platform** (see cross-platform analysis).

## Prerequisites
- Python 3.12+ (dev environment observed 3.15.2), Node 20+ (observed 26), Git.
- Redis for Windows (native build, Memurai, or WSL) if async jobs are enabled.
- Reverse proxy (Caddy/IIS/nginx-for-Windows) for HTTPS.

## Layout
Use a single application root, e.g. `%APPDATA%\trading-platform` for data/logs and a project dir for
code. All paths resolved via `pathlib`/settings (`BASE_DIR`, `LOG_DIR`, `DATA_DIR`), never hardcoded.

## Steps (outline)
1. `py -m venv .venv` then `.venv\Scripts\activate`.
2. `pip install -r requirements.txt` (pinned).
3. Configure `.env` (see `configuration.md`); generate `ENCRYPTION_KEY`; keep `LIVE_TRADING_ENABLED=false`.
4. `python manage.py migrate`.
5. Build frontend: `npm ci && npm run build`; serve static via proxy.
6. Run API: production WSGI/ASGI server (waitress/gunicorn-windows/uvicorn).
7. Run Celery: `celery -A config worker --pool=threads -l info` (Windows-safe pool) + beat.
8. Run worker supervisor: `python manage.py run_strategy_supervisor`.
9. Register as services **optionally** (NSSM / Windows Service wrapper) — the app does not require it.

## Operations
- Logs in `LOG_DIR`; rotation configured.
- Graceful shutdown stops workers (supervisor) then Celery/API.
- Firewall: expose only the reverse proxy; DB file not shared.
- Backups per `backup_recovery.md`.

## Service management note
Cron/Task Scheduler are **not** used for application-critical execution; scheduling is in-app.
