# Linux Deployment (Ubuntu)

**Status: planned; not yet validated on this platform.**

## Prerequisites
- Python 3.12+, Node 20+, Git, Redis, nginx (or Caddy) reverse proxy.

## Steps (outline)
1. Create a dedicated system user; clone repo to `/opt/trading-platform` (configurable).
2. `python3 -m venv .venv`; `pip install -r requirements.txt`.
3. `.env` with secrets; `ENCRYPTION_KEY`; `LIVE_TRADING_ENABLED=false`.
4. `python manage.py migrate`; `collectstatic`.
5. Build frontend (`npm ci && npm run build`), serve via nginx.
6. Services via **systemd** units: `trading-api`, `trading-celery`, `trading-beat`,
   `trading-supervisor`. Example unit uses `ExecStart` with explicit argv, `Restart=on-failure`,
   `EnvironmentFile=.env`.
7. Reverse proxy (nginx) terminates TLS; proxy to API.

## Operational notes
- Redis via systemd; DB file permissions restricted to app user.
- Firewall (ufw): allow 443 (proxy) only; SSH restricted.
- Logs to journald or files; rotation configured.
- Graceful shutdown via systemd `SIGTERM`; supervisor handles worker stop.

## Systemd sketch
```ini
[Service]
WorkingDirectory=/opt/trading-platform/backend
ExecStart=/opt/trading-platform/.venv/bin/python manage.py run_strategy_supervisor
Restart=on-failure
EnvironmentFile=/opt/trading-platform/.env
```

## Cross-platform parity
Execution logic is identical to Windows; only process management/service wiring differs. Validate in
Phase 11.
