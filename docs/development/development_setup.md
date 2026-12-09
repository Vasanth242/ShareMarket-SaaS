# Development Setup

## Observed environment (Phase 0, this machine)
| Tool | Version |
|---|---|
| OS | Windows (win32) |
| Python | 3.15.2 |
| py launcher | 3.15.2 |
| Node | v26.13.1 |
| npm | 12.2.3 |
| Git | 2.56.1.windows.1 |
| Docker | **not installed** |

> Note: Python 3.15 is newer than the Django version pinned during Phase 2 may support; the backend
> phase will pin a supported Python (recommend 3.12) via `py -3.12` venv or document the chosen
> supported interpreter. This is flagged, not assumed.

## Backend setup (planned, Phase 2)
```
cd backend
py -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

## Frontend setup (prototype now)
```
cd design-prototype
npm install
npm run dev      # http://localhost:5174
npm run build    # production build check
```

## Conventions
- `.env` from `.env.example`; never commit `.env`.
- Paths via `pathlib`; no hardcoded OS paths.
- Keep `LIVE_TRADING_ENABLED=false` locally.

## Repository layout (Phase 1)
`docs/`, `design-prototype/`, `tests/` (plan only), `strategy_sources/` (user-provided).
Backend/frontend production dirs arrive in Phase 2.

## Phase 2 — actual backend/frontend setup

### Backend (Django 5.2.19 LTS, DRF 3.18.3)
```powershell
cd backend
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py runserver
```
Run tests:
```powershell
python manage.py test --settings=config.settings.testing
```
Settings: `config.settings.development` (default), `.testing`, `.production`.
Environment is read from real env vars and `backend/.env` (never committed).

### Frontend (React + TS + Vite)
```powershell
cd frontend
npm install
npm run dev        # http://localhost:5173, proxies /api and /health to :8000
npm run build
npm run typecheck
```
The approved `design-prototype/` remains untouched as the design reference.

### Runtime notes
- Dev machine Python is 3.15.2; Django 5.2 officially supports 3.10–3.13. Deployment should use
  Python 3.12/3.13 (see ADR-0013). CI tests 3.12 and 3.13 on Windows and Linux.
- Background processing (Redis/Celery) is intentionally deferred (ADR-0014).
