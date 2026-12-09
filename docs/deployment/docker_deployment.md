# Docker Deployment

**Status: documented only — Docker is not installed in the current dev environment (verified). Not
validated here.** Windows Docker (WSL2/Hyper-V) and Linux Docker behavior is not assumed identical.

## Services (Compose)
- `db` — PostgreSQL (preferred for Docker) or a mounted SQLite volume for single-host.
- `redis` — broker for Celery.
- `backend` — Django API (gunicorn/uvicorn).
- `celery` — worker (`prefork` on Linux containers).
- `supervisor` — `run_strategy_supervisor` (one container; manages strategy workers).
- `frontend` — nginx serving the built SPA + reverse proxy to backend.

## Sketch (`docker-compose.yml`)
```yaml
services:
  redis:
    image: redis:7
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: trading
      POSTGRES_USER: trading
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    volumes: [pgdata:/var/lib/postgresql/data]
  backend:
    build: ./backend
    env_file: .env
    depends_on: [db, redis]
    command: gunicorn config.wsgi -b 0.0.0.0:8000
  celery:
    build: ./backend
    env_file: .env
    command: celery -A config worker -l info
    depends_on: [redis, db]
  supervisor:
    build: ./backend
    env_file: .env
    command: python manage.py run_strategy_supervisor
    depends_on: [db, redis]
  frontend:
    build: ./frontend
    ports: ["443:443"]
volumes:
  pgdata:
```

## Notes
- Secrets via env/`.env` (not baked into images).
- Volumes for DB + uploaded/state files.
- One supervisor container per host; do not scale it blindly (duplicate-worker risk).
- `LIVE_TRADING_ENABLED=false` in all non-production profiles.
- Docker on Windows: verify path mounts, networking, and restart behavior separately.
