# Local Release Candidate — Deployment Review

Status: **READY FOR LINUX STAGING / NOT DEPLOYED**. No VPS access, broker order,
production Telegram send, commit or push was performed.

## Exact staging directory layout

The reviewed templates assume these exact paths:

```text
/home/trader/sharemarket-staging/
├── app/
│   └── backend/                    # Django checkout and manage.py
├── .venv/bin/python                # Django runtime
├── data/
│   ├── db.sqlite3                  # Django database
│   ├── staticfiles/                # collected frontend/backend static files
│   ├── logs/                       # application logs
│   └── st_lock_snapshots/          # ST read-only snapshots
└── .env                            # protected Django environment file

/opt/index-avg/
├── .venv/bin/python                # isolated original-plugin runtime
├── source/                         # read-only original Index-avg source
├── original_plugin/main.py         # actual PAPER runner entry point
├── paper_service/feed_main.py      # market-data-only feed entry point
├── config.json                     # sanitized PAPER configuration
└── data/
    ├── trading.db                  # original papertrader Store
    ├── index-avg-runtime.json      # runner status/heartbeat
    ├── index-avg-control/          # fixed manual-close command/result queue
    └── index-paper-telemetry.jsonl # runner telemetry spool

/etc/index-paper/
├── runner.env                      # runner settings, mode 0600
└── feed.env                        # feed-only Kite credentials, mode 0600

/var/lib/index-paper/
├── telemetry/                      # Django ingestion spool
├── quarantine/                    # quarantined telemetry
└── (backup files)                  # approved snapshots

/run/index-paper/
└── feed.sock                       # Unix socket, group-readable to runner

/opt/sharemarket/ops/control_agent/ # control-agent code
/etc/sharemarket-control/
└── paper-agent.key                 # HMAC key, mode 0600
/var/lib/sharemarket-control-paper/
└── nonces.db                       # replay protection database
/run/sharemarket-control-paper/
└── control.sock                    # restricted PAPER control socket
```

The exact deployment paths are templates, not host facts. The read-only VPS audit
must confirm the users, groups, checkout locations, mount points and ownership
before any file is installed.

## Settings

- Local development: `config.settings.development`
- Tests: `config.settings.testing`
- Staging/production-like: `config.settings.staging` (production checks, `DEBUG=False`)
- Production: `config.settings.production`

Staging must supply:

```text
DJANGO_SETTINGS_MODULE=config.settings.staging
DJANGO_SECRET_KEY=<>=32 random chars, not a placeholder>
DJANGO_ALLOWED_HOSTS=<staging hosts>
BROKER_ENCRYPTION_KEY=<valid Fernet key>
CSRF_TRUSTED_ORIGINS=<https origins>
INDEX_PAPER_OWNER_EMAIL=<owning PAPER operator email>
INDEX_PAPER_TELEMETRY_DIR=<spool directory>
INDEX_PAPER_NOTIFICATIONS_ENABLED=0
ST_NOTIFICATIONS_ENABLED=0
```

Additional Django settings that must be explicitly reviewed:

```text
DJANGO_TIME_ZONE=Asia/Kolkata
DATA_DIR=/home/trader/sharemarket-staging/data
LOG_DIR=/home/trader/sharemarket-staging/data/logs
LOG_JSON=1
ST_INTEGRATION_SPOOL_DIR=<read-only ST integration spool>
ST_LOCK_DB_PATH=<ST-owned SQLite path, never opened directly by Django>
ST_LOCK_SNAPSHOT_DIR=/home/trader/sharemarket-staging/data/st_lock_snapshots
ST_TELEMETRY_DIR=<read-only ST telemetry spool>
```

Index-avg PAPER runner environment:

```text
INDEX_AVG_SOURCE_DIR=<read-only original Index-avg path>
INDEX_AVG_CONFIG=<sanitized PAPER config path>
INDEX_AVG_DB=<PAPER Store database>
INDEX_AVG_TELEMETRY=<JSONL spool matching index-paper-*.jsonl>
INDEX_AVG_RUNTIME_STATUS=<runtime JSON status path>
INDEX_AVG_CONTROL_DIR=<manual-close command/result queue>
INDEX_AVG_PYTHON=<venv python>
INDEX_AVG_RUNNER_CWD=<Index-avg source directory>
INDEX_PAPER_FEED_SOCKET=<Unix socket path>
INDEX_AVG_DETERMINISTIC_REPLAY=0
INDEX_AVG_SHUTDOWN_TIMEOUT=10
INDEX_AVG_MANAGED_BY_SYSTEMD=true
```

`INDEX_AVG_MANAGED_BY_SYSTEMD=true` makes Django refuse direct `Popen`
start/stop; systemd is the sole runner supervisor and fixed actions go through
the restricted PAPER control agent.

Feed service environment:

```text
INDEX_PAPER_KITE_API_KEY=<market-data-only Kite API key>
INDEX_PAPER_KITE_ACCESS_TOKEN=<market-data-only access token>
INDEX_PAPER_FEED_TOKENS={"<instrument_token>":"<symbol>", ...}
INDEX_PAPER_FEED_SOCKET=/run/index-paper/feed.sock
```

The feed service must not receive Django secrets, broker encryption keys,
Telegram tokens, control-agent HMAC keys or any order capability. The runner
must not receive Kite credentials or Telegram credentials.

The runner process must not receive broker order credentials. Only the
market-data feed process holds market-data credentials.

## Migrations

Reviewed local chain:

```text
index_paper/0001_initial.py
index_paper/0002_seed_strategy.py
index_paper/0003_runtime.py
index_paper/0004_ownership.py
notifications/0003_outbox.py
```

Required pre-deploy checks:

```bash
python manage.py makemigrations --check --dry-run
python manage.py migrate --plan
python manage.py migrate
python manage.py seed_rbac
```

`0004_ownership` adds nullable owner fields. Existing unowned PAPER rows are
not visible to non-admin users after deployment; assign an owner before
enabling a user-facing PAPER view.

## Systemd templates

Reviewed under `ops/systemd/`:

- `index-paper.service` now launches `python -m original_plugin.main` and binds to the feed unit with `BindsTo=index-paper-feed.service`.
- `index-paper-feed.service` remains the market-data-only feed unit.
- `sharemarket-control-paper.service` is the restricted PAPER control agent.
- `sharemarket-notification-outbox.service` uses `config.settings.staging`,
  `User=sharemarket` and a protected `EnvironmentFile=/etc/sharemarket/sharemarket.env`.

Templates are not installed. Verify on staging:

```bash
systemctl cat index-paper.service index-paper-feed.service
systemd-analyze verify ops/systemd/index-paper.service ops/systemd/index-paper-feed.service
systemctl show index-paper.service -p User -p Group -p EnvironmentFiles
```

Do not run systemd units until the host audit, permissions, paths and capacity
gate are approved.

## Secrets

- Staging env file permissions: `0600`, owned by the service account.
- `BROKER_ENCRYPTION_KEY` stays in Django settings only.
- Kite market-data credentials stay in the feed service environment only.
- Index-avg runner has no order client and no Telegram provider token.
- Control-agent HMAC keys are file-based and separate from Django.
- No secret files are committed in this workspace.

## Required directories and permissions

Recommended ownership and permissions, subject to the VPS audit:

```text
/home/trader/sharemarket-staging             trader:trader 0750
/home/trader/sharemarket-staging/app/backend trader:trader 0750
/home/trader/sharemarket-staging/data        sharemarket:sharemarket 0750
/home/trader/sharemarket-staging/data/logs   sharemarket:sharemarket 0750
/opt/index-avg                       root:root 0755 (source read-only to indexpaper)
/opt/index-avg/.venv                 root:root 0755
/var/lib/index-paper                 indexpaper:indexpaper 0750
/var/lib/index-paper/telemetry               indexpaper:indexpaper 0750
/run/index-paper                             indexpaper:indexpaper 0750
/etc/index-paper/*.env                       indexpaper:indexpaper 0600
/etc/sharemarket-control/paper-agent.key     root:sharemarket-control-paper 0600
/var/lib/sharemarket-control-paper           sharemarket-control-paper:sharemarket-control-paper 0750
/run/sharemarket-control-paper               sharemarket-control-paper:sharemarket-control-paper 0750
```

The Django service account must be able to read the telemetry spool and write
the Django database/log/static directories. It must not read the feed
credentials, runner environment or control-agent HMAC key. The runner must be
able to read the original source and sanitized config, write the original
Store, runtime status, control queue and telemetry spool, but must not write
ST data or Django-owned files.

## Build and static

Local evidence:

```text
frontend npm run typecheck: exit 0
frontend npm run build: exit 0
backend Python compileall: exit 0
django makemigrations --check: No changes detected
```

Before staging:

```bash
cd frontend && npm ci && npm run build
cd backend && python manage.py collectstatic --noinput
```

## Backend, frontend, feed and PAPER runner service requirements

- Django/Gunicorn or ASGI service: staging settings, protected environment,
  database migrations, static files, reverse proxy/TLS, and a dedicated
  `sharemarket` service account.
- Frontend: build once from the release artifact and serve the `dist/` output
  from the approved web root; do not build on the VPS from an unpinned source.
- `index-paper-feed.service`: market-data-only, `indexpaper` identity,
  `feed.env`, Unix socket, `BindsTo`/dependency ordering and restart policy.
- `index-paper.service`: original adapter only, `indexpaper` identity,
  `runner.env`, `original_plugin.main`, feed dependency and
  `INDEX_AVG_SHUTDOWN_TIMEOUT`.
- `sharemarket-control-paper.service`: restricted PAPER control agent only,
  separate HMAC key and nonce database; it must never expose ST actions.
- `sharemarket-notification-outbox.service` plus timer: only enable after a
  non-production provider/chat is configured and the outbox worker has been
  reviewed.

The templates do not include a Django WSGI/ASGI service or reverse-proxy
configuration. Those are unresolved deployment prerequisites.

## Resource and capacity requirements

The previous local estimate was approximately 458 MiB RAM plus 1 GiB swap.
This is not a host acceptance result. Before deployment, the VPS audit must
record:

- total/available RAM and swap;
- CPU and disk capacity;
- filesystem type and free inode/data space;
- memory and CPU limits for Django, feed, runner, control agent and notifier;
- SQLite WAL behavior and expected database growth;
- telemetry and quarantine retention;
- process/thread count and open-file/socket limits;
- backup storage and restore capacity.

No service may be enabled until measured headroom is approved for all existing
ST LIVE services and the new PAPER services.

## Rollback

1. Stop the Index-avg PAPER runner first.
2. Disable the PAPER ingestion timer/worker.
3. Restore the PAPER database and telemetry spool from the approved backup.
4. Roll back the application release.
5. If the schema rollback is required, migrate `index_paper` to the approved
   previous migration. `0004_ownership` must not be reversed while owned PAPER
   rows exist without an export.
6. Do not touch ST LIVE tables, ST service state or broker orders.
7. Rebuild frontend static assets from the restored release.
8. Verify `/api/v1/index-paper/health/` and `/live/index-monitor` before
   re-enabling PAPER ingestion.

## Safe verification commands

Run only after the host audit and with read-only access:

```bash
systemctl cat index-paper.service index-paper-feed.service
systemd-analyze verify ops/systemd/index-paper.service ops/systemd/index-paper-feed.service
systemctl show index-paper.service -p User -p Group -p EnvironmentFiles
systemctl show index-paper-feed.service -p User -p Group -p EnvironmentFiles
stat -c '%U:%G %a %n' /etc/index-paper/*.env
stat -c '%U:%G %a %n' /run/index-paper /var/lib/index-paper
sudo -u indexpaper test -r /etc/index-paper/runner.env
sudo -u indexpaper test -r /etc/index-paper/feed.env
sudo -u sharemarket test -r /home/trader/sharemarket-staging/.env
```

Do not use `systemctl start`, `stop`, `restart`, `enable`, `disable`, `daemon-reload`
or a live broker/Telegram command during the read-only audit.

## Remaining release gates

- Approved read-only VPS audit: host, paths, users, groups, systemd, capacity.
- Confirmed Django WSGI/ASGI and reverse-proxy service definitions.
- Confirmed deployment identities, ownership and filesystem permissions.
- Confirmed real secret provisioning and credential separation.
- Confirmed backup/restore storage and retention.
- Real KiteTicker/instrument/depth/reconnect validation on Linux.
- Telegram provider test with non-production credentials.
- Shutdown-timeout test on Linux (Windows SIGTERM does not model a process that
  ignores termination).
- Cross-user isolation browser verification after assigning PAPER ownership.
- Multiple-position actual process restore across two indices (adapter test
  exists; actual process-level two-index session remains to be run).
