# Phase 2 — Foundation Implementation Notes

## What was built
Backend (Django 5.2 LTS + DRF) and frontend (React + TS + Vite) foundations. **No authentication,
trading, broker, subscription or strategy execution.** Application remains non-trading.

## Backend structure
```
backend/
  manage.py
  requirements.txt
  .env.example
  config/
    settings/{base,development,testing,production}.py
    urls.py  wsgi.py  asgi.py
  apps/
    core/          # env, logging, errors, health, request-id, sqlite pragmas
    jobs/          # TaskQueue interface + Null/Inline backends + registry
    strategy_runtime/  # WorkerSupervisor contract + DisabledSupervisor
  services/        # business-logic package (later phases)
```

## Settings separation
- `base` — shared, env-driven, portable paths (`DATA_DIR`, `LOG_DIR`), SQLite, DRF, CORS, logging.
- `development` — DEBUG on, permissive host/CORS (never production).
- `testing` — in-memory SQLite, fast hashers, locmem email.
- `production` — requires `DJANGO_SECRET_KEY` + `DJANGO_ALLOWED_HOSTS`; refuses insecure secret;
  HSTS, SSL redirect, secure cookies, CSRF trusted origins.

## Endpoints
| Path | Purpose |
|---|---|
| `GET /health/live/` | liveness |
| `GET /health/ready/` | readiness (DB check; 503 on failure) |
| `GET /health/` | aggregate summary |
| `GET /api/v1/` | API root / version info |
| `GET /api/v1/health/` | versioned readiness |

## Error handling
Central DRF exception handler returns `{"error": {code, message, details?, request_id}}`.
`handler404`/`handler500` return the same JSON shape. Unhandled exceptions are logged server-side
with full detail; clients get a safe message. No tracebacks leaked.

## Logging
Structured JSON (production) / plain (dev) via `apps.core.logging_config`; console + rotating file in
`LOG_DIR`; request id attached via contextvar and `X-Request-ID` header.

## Frontend structure
```
frontend/src/
  api/{client,errors}.ts     # centralized fetch + ApiError
  hooks/useAsync.ts          # loading/error/data
  services/health.ts         # health endpoints
  components/{ui,states}.tsx # design-system components + states
  layouts/AppShell.tsx       # sidebar + topbar
  app/navigation.ts          # nav config
  features/dashboard/        # backend health dashboard
  features/common/           # placeholder pages (explicit phase labels)
```
Routing covers all primary/admin sections; unbuilt ones show a truthful placeholder. Design tokens
match the approved Phase 1 dark theme.

## Notable decisions
- `BACKGROUND_TASK_BACKEND` defaults to `null` (no Redis/Celery).
- SQLite WAL + foreign_keys + synchronous=NORMAL applied on connect.
- DRF auth classes empty and permissions `AllowAny` — **foundation only**; Phase 3 replaces this.

## Verification (executed)
- `manage.py check` → 0 issues.
- `manage.py migrate` → OK (SQLite created).
- `manage.py test --settings=config.settings.testing` → 18 tests pass.
- Frontend `npm run build` → OK (44 modules); `npm run typecheck` → clean.
