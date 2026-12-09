# 12 — Linux Deployment Architecture

## 1. Current server assumption (from 14A brief, not re-verified here)

Ubuntu 24.04, 1 vCPU, ~1 GB RAM, existing `st-trader.service`,
`st-market-session.service`, `st-market-session.timer`.

## 2. Capacity assessment (1 vCPU / 1 GB)

| Service | CPU | RAM (RSS) | Verdict |
|---|---|---|---|
| ST trader (existing) | bursty | ~250–450 MB (Selenium spikes) | Must stay; highest priority |
| Nginx | low | ~20–30 MB | Fine |
| Gunicorn (1 worker) | low | ~150–250 MB | Fine; 2+ workers risky |
| Integration adapter | very low | ~30–50 MB | Fine |
| PostgreSQL | moderate | ~150–250 MB | Tight but feasible with small `shared_buffers` |
| Redis | low | ~30–60 MB | Tight |
| Celery worker | moderate | ~120–200 MB | **Not advisable** on 1 GB alongside ST/Postgres |

**Conclusion:** 1 vCPU/1 GB cannot comfortably run ST + Django + PostgreSQL + Redis + Celery
concurrently. Recommendation: separate the web stack from the ST host, or upgrade to ≥2 vCPU/4 GB
before enabling Celery/PostgreSQL. Until then, keep SQLite, no Celery, one Gunicorn worker.

## 3. Recommended layouts

**A. Current single host (minimal, lowest risk for ST):**
ST unchanged; adapter on same host; Django+Nginx on same host only if RAM allows; PostgreSQL off-host
or deferred; no Celery.

**B. Split host (recommended):**
ST host unchanged; adapter reads local files and pushes over mTLS to a web host running
Django/Nginx/PostgreSQL/Redis/Celery.

## 4. Ports and network

| Component | Port | Exposure |
|---|---|---|
| Nginx | 443 | public |
| Gunicorn | 8000 | loopback |
| PostgreSQL | 5432 | private only |
| Redis | 6379 | loopback/private, requirepass |
| Adapter push | 8443/mTLS | private |
| ST | none | n/a |

## 5. systemd units (future)

`sharemarket-api`, `sharemarket-adapter`, `sharemarket-worker`, `sharemarket-beat`,
existing `st-trader`, existing `st-market-session`. Hardening:
`NoNewPrivileges`, `ProtectSystem=strict`, `PrivateTmp`, restricted `ReadWritePaths`, dedicated users.

## 6. Startup order

PostgreSQL → Redis → Django (migrations) → Gunicorn → adapter → worker/beat. ST independent.

## 7. Health and logging

`/health/live`, `/health/ready` for probes; per-service health rows; structured JSON logs to
journald with rotation; no secrets in logs. Retention aligned with `05`.

## 8. Backups

Nightly PostgreSQL `pg_dump` + WAL archiving (or SQLite backup API while SQLite is used); config/secrets
backup separately; restore tested monthly; ST files are ST's responsibility.

## 9. Rollback

Keep previous release directory + DB backup + systemd unit; rollback by switching symlink and
restoring DB; ST untouched throughout. Cutover rollback is defined in 14F.

## 10. Non-goals

No installation commands are provided or executed in 14B. Nothing here is validated on the server.
