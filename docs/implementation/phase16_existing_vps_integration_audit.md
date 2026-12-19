# Phase 16 — Existing VPS Integration Audit

Audit time: 2026-12-17 17:04–17:20 UTC
Mode: read-only over SSH as `trader`
SSH: **SUCCESS** using the existing Windows SSH agent identity
Host: `ubuntu-s-1vcpu-512mb-10gb-blr1`
Address: `168.144.214.252`

Status: **NOT READY FOR STAGING**
No VPS files, permissions, services, timers, Nginx, database, broker or Telegram
state was changed. No broker or Telegram call was made.

## 1. Executive summary

The existing ShareMarket service is running and healthy at the HTTP/service
level, and ST monitoring timers are active. The Phase 16 integration target is
not ready:

1. **Index-avg PAPER is not deployed.** `/home/trader/Index-avg` is missing and
   `/home/trader/sharemarket-staging/app/Index-avg` is an empty directory.
2. **Required migrations are unapplied.** The database has no `index_paper_*`
   tables and no notification outbox table; `index_paper.0001`–`0004` and
   `notifications.0003` are unapplied.
3. **No PAPER/control service accounts exist.** Only `trader` exists.
4. **Django and ST LIVE share the `trader` OS identity.** ShareMarket can read
   the ST `.env` (mode 600, trader-owned) and the ST tree.
5. **No Index-avg, control-agent or notification-outbox units are installed.**
6. **Telegram is not configured or deployed.**
7. **No current pre-change database backup was found.**
8. **The lock snapshot files were timestamped 09:50 UTC while the timer reported
   later runs; investigate before relying on freshness.**

## 2. SSH result

The supplied identity was usable through the Windows SSH agent:

```powershell
ssh -o BatchMode=yes -o ConnectTimeout=10 trader@168.144.214.252 \
  "whoami; hostname"
```

Result:

```text
trader
ubuntu-s-1vcpu-512mb-10gb-blr1
SSH_EXIT=0
```

The private key was not read, copied, displayed or uploaded. No SSH
configuration or `authorized_keys` was changed.

## 3. VERIFIED FROM VPS

### 3.1 Host and resources

Commands: `date`, `uname -a`, `hostnamectl`, `nproc`, `free -m`, `swapon --show`,
`df -hT`, `df -i`, `lsblk`, `uptime`.

Measured at 2026-12-17 17:04:39 UTC:

```text
Hostname: ubuntu-s-1vcpu-512mb-10gb-blr1
OS: Ubuntu 24.04.5 LTS
Kernel: 6.8.0-151-generic #151-Ubuntu SMP PREEMPT_DYNAMIC
Virtualization: kvm / DigitalOcean Droplet
CPU: 1 vCPU
Uptime: 17 days, 35 minutes
Load average: 0.14, 0.18, 0.13

RAM:    total 961 MiB, used 505 MiB, available 455 MiB
Swap:   total 1023 MiB, used 74.5 MiB
Root:   24G total, 12G used, 13G available, 48% used
Inodes: 6% used
```

Memory highlights from `ps -eo ... --sort=-%mem`:

```text
systemd-journald   RSS 139,976 KiB
gunicorn worker    RSS  79,168 KiB
fail2ban-server    RSS  40,212 KiB
snapd              RSS  28,636 KiB
multipathd         RSS  27,424 KiB
gunicorn master    RSS  26,636 KiB
```

The read-only `dmesg -T | grep -iE 'oom|killed process'` returned no OOM lines.
This is limited by the account’s kernel-log permissions; treat full OOM history
as NOT VERIFIED.

### 3.2 ShareMarket service

`systemctl show sharemarket.service` / `systemctl cat sharemarket.service`:

```text
LoadState=loaded
ActiveState=active
SubState=running
MainPID=379572
User=trader
Group=trader
Restart=on-failure
KillMode=control-group
FragmentPath=/etc/systemd/system/sharemarket.service
EnvironmentFile=/home/trader/sharemarket-staging/app/backend/.env
```

ExecStart:

```text
/home/trader/sharemarket-staging/.venv/bin/gunicorn config.wsgi:application
  --worker-class gthread --workers 1 --threads 2 --timeout 60
  --bind 127.0.0.1:8000 --access-logfile - --error-logfile -
```

Unit environment:

```text
DJANGO_SETTINGS_MODULE=config.settings.staging
PYTHONUNBUFFERED=1
```

The unit has `PrivateTmp=true` and `NoNewPrivileges=true`; it does not protect
the home directory or separate the OS user from ST.

Service checks:

```text
manage.py check                        System check identified no issues
https://168.144.214.252/health/live/   HTTP 200
https://168.144.214.252/health/ready/  HTTP 200
https://168.144.214.252/               HTTP 200
```

Django 5.2.19 is installed. Loaded settings use:

```text
ENGINE=django.db.backends.sqlite3
NAME=/home/trader/sharemarket-staging/data/db.sqlite3
DEBUG=False
ALLOWED_HOSTS_SET=True
```

The local `http://127.0.0.1:8000/health/live/` request returned 301 because
`SECURE_SSL_REDIRECT` is active; HTTPS health returned 200.

Recent Gunicorn logs showed successful `/api/v1/integration/st-monitor/*` and
health requests. No errors were observed in the sampled log excerpt.

### 3.3 ST LIVE service and session supervision

`st-trader.service`:

```text
LoadState=loaded
ActiveState=inactive
SubState=dead
MainPID=0
User=trader
Group=(default)
Restart=on-failure
KillMode=control-group
FragmentPath=/etc/systemd/system/st-trader.service
DropInPaths=/etc/systemd/system/st-trader.service.d/telemetry.conf
ExecStart=/home/trader/STdailytouchzerodha/.venv/bin/python /home/trader/STdailytouchzerodha/auth.py
Last stop: 2026-12-17 09:50:31 UTC, code=killed/status=15/TERM
```

No ST process (`STdailytouchzerodha`, `auth.py`, `scanner_FNO`) was present at
audit time. This is expected after the 15:20 IST service stop.

Telemetry drop-in:

```ini
[Service]
Environment=ST_TELEMETRY_ENABLED=1
Environment=ST_TELEMETRY_DIR=/home/trader/sharemarket-staging/data/st-telemetry
```

`st-market-session.timer` is active and runs every minute. The oneshot
`st-market-session.service` last ran at 17:07:14 UTC and exited 0. Its command
is `python -m market_scheduler.market_session_controller --execute`. The
existing ST session controller remains the owner of ST start/stop. No duplicate
ST process was observed.

ST journal entries were **NOT VERIFIED** because the `trader` account could not
read the relevant journal records.

### 3.4 Telemetry ingestion and lock snapshot

`sharemarket-st-telemetry-ingest.timer` is active, every 15 seconds. The oneshot
service last ran at 17:07:31 UTC, exit 0.

Spool files:

```text
/home/trader/sharemarket-staging/data/st-telemetry/
  st-telemetry-2026-12-16.jsonl  854,574 bytes
  st-telemetry-2026-12-17.jsonl  923,238 bytes
  telemetry-health.json
```

The ingestion log reported offsets equal to current file sizes with
`processed=0`, `duplicates=0`, `quarantined=0`, and no error. The currently
written records were already ingested.

`sharemarket-st-lock-snapshot.timer` is active with minutely scheduling. The
service log showed a successful capture at 09:50:03 UTC with 84 rows and
`journal_mode=delete`. Snapshot files have mtime 09:50 UTC. Because the timer
reported later runs, **WARNING:** confirm whether the capture script skips
unchanged sources or whether the snapshot is stale.

### 3.5 Paths and Git state

Verified directory ownership/modes:

```text
/home/trader/sharemarket-staging              trader:trader 775
/home/trader/sharemarket-staging/app          trader:trader 775
/home/trader/sharemarket-staging/app/backend  trader:trader 775
/home/trader/sharemarket-staging/.venv        trader:trader 775
/home/trader/sharemarket-staging/data         trader:trader 775
/home/trader/sharemarket-staging/logs         trader:trader 775
/home/trader/sharemarket-staging/backups      trader:trader 775
/var/www/sharemarket                          root:root (site root)
/home/trader/STdailytouchzerodha              trader:trader 775
```

Missing/empty:

```text
/home/trader/Index-avg                              MISSING
/home/trader/sharemarket-staging/app/Index-avg      exists, EMPTY
/etc/index-paper                                    MISSING
/etc/sharemarket-control                            MISSING
```

ShareMarket Git:

```text
HEAD 9aea1ea Add isolated Index-avg PAPER monitoring
status: ?? backend/config/settings/staging.py.backup
```

ST Git:

```text
HEAD 77f0e910a47c457efe043c8ceeeaa8fc59195e65
Untracked runtime files only: closed_trades_today.json, logs/,
scanner_FNO_reclaim_live-1min.py.bak_20261019,
tests/test_broker_sl_fill.py.bak_20261020
```

Tracked ST source files were not reported modified by `git status`.

### 3.6 Users and permissions

```text
trader uid=1000 gid=1000 groups=1000(trader),27(sudo),100(users)
```

Missing accounts/groups:

```text
indexpaper, sharemarket, sharemarket-control-paper, sharemarket-control-st
```

`namei` shows `/home/trader` is `trader:trader 750`; the staging, data, logs
and backups directories are `trader:trader 775`. The Django process running as
`trader` can read `/home/trader/STdailytouchzerodha/.env` (600, trader-owned)
and can access the ST source tree.

### 3.7 Environment files

Verified modes:

```text
/home/trader/sharemarket-staging/app/backend/.env   trader:trader 600
/home/trader/STdailytouchzerodha/.env               trader:trader 600
```

Variable names only in the ShareMarket `.env`:

```text
DJANGO_SETTINGS_MODULE
DJANGO_SECRET_KEY
DJANGO_DEBUG
DJANGO_ALLOWED_HOSTS
DJANGO_TIME_ZONE
DATA_DIR
LOG_DIR
LOG_JSON
BROKER_ENCRYPTION_KEY
REGISTRATION_ENABLED
ACCESS_TOKEN_MINUTES
REFRESH_TOKEN_DAYS
REFRESH_COOKIE_NAME
REFRESH_COOKIE_SECURE
CORS_ALLOWED_ORIGINS
ST_INTEGRATION_SPOOL_DIR
ST_LOCK_DB_PATH
ST_LOCK_SNAPSHOT_DIR
CSRF_TRUSTED_ORIGINS
```

Missing names:

```text
TELEGRAM_BOT_TOKEN
TELEGRAM_CHAT_ID
TELEGRAM_NOTIFICATIONS_ENABLED
INDEX_PAPER_OWNER_EMAIL
INDEX_PAPER_TELEMETRY_DIR
INDEX_AVG_SOURCE_DIR
INDEX_AVG_CONFIG
INDEX_AVG_DB
INDEX_AVG_TELEMETRY
INDEX_AVG_RUNTIME_STATUS
INDEX_AVG_CONTROL_DIR
INDEX_PAPER_FEED_SOCKET
```

The ST `.env` exists at mode 600; its variable names were not readable by the
audit command and are **NOT VERIFIED**. No secret values were read or shown.

### 3.8 Database and migration state

Read-only SQLite inspection:

```text
integration_stevent              2963 rows
integration_stexecution           20 rows
integration_stpositionsnapshot    21 rows
index_paper_* tables             MISSING
notifications_notificationoutbox MISSING
```

`showmigrations --plan`:

```text
[ ] index_paper.0001_initial
[ ] index_paper.0002_seed_strategy
[ ] index_paper.0003_runtime
[ ] index_paper.0004_ownership
[ ] notifications.0003_outbox
```

Applied notifications migrations are only `0001_initial` and
`0002_notificationdelivery`. The deployed application has the code for the
newer schema on disk, but the database has not been migrated.

### 3.9 Nginx and HTTPS

`nginx.service` is active/running, `MainPID=331349`.

Verified `/etc/nginx/sites-available/sharemarket`:

- HTTP 80 redirects to HTTPS, preserving ACME challenge.
- HTTPS 443 uses `/etc/letsencrypt/live/168.144.214.252-prod/fullchain.pem` and
  `privkey.pem`.
- Frontend root is `/var/www/sharemarket`.
- `/api/` and `/health/` proxy to `http://127.0.0.1:8000`.
- `/static/` aliases `/var/www/sharemarket-django-static/`.
- SPA fallback is `try_files $uri $uri/ /index.html`.

TLS certificate observed through a local TLS connection:

```text
Issuer: Let's Encrypt YE2
notBefore: Dec 17 15:00:15 2026 GMT
notAfter:  Dec 24 07:00:14 2026 GMT
```

`snap.certbot.renew.timer` is active; next scheduled run was 2026-12-17 23:47 UTC.

`sudo -n nginx -t` could not run because `trader` requires a sudo password.
Nginx syntax is **NOT VERIFIED**.

### 3.10 Backup state

```text
/home/trader/sharemarket-staging/backups/
  pre-pull-20261212-133450/
  st-monitor-20261211-035733/
  st-monitor-20261211-035914/
```

Observed files are old pre-pull config backups and the 11 December ST monitor
database backup. No current pre-Phase-16 ShareMarket database backup was
found. Restore has not been tested.

## 4. OWNER-PROVIDED / NOT RE-VERIFIED

- Initial deployment, HTTPS setup, Certbot dry-run and previous application
  readiness claims.
- Local test results: 647 backend tests, 25 Index Paper tests, 23 notification
  tests, 11 original-plugin tests, 19 legacy paper tests (one Windows skip),
  7 control-agent tests, 2 reconciliation tests, frontend build/typecheck and
  staging check. These are local results, not VPS runtime results.
- The ST source commit and runtime files are not verified against a separately
  approved baseline beyond the observed Git state.
- Exact backup contents and restore capability.

## 5. NOT VERIFIED

- `nginx -t` syntax check (sudo password required).
- ST `.env` variable names (file exists, mode verified).
- ST journal output (journal permission).
- Full OOM history (kernel-log permission may hide records).
- Nginx private-key ownership/mode (no permission to inspect `/etc/letsencrypt`).
- Lock-snapshot capture semantics when the source is unchanged.
- ST LIVE runtime behavior during active market hours; audit occurred after the
  15:20 IST stop.

## 6. MISSING

```text
/home/trader/Index-avg
original_plugin.main on the VPS
index-paper.service
index-paper-feed.service
sharemarket-control-paper.service
sharemarket-control-st.service
sharemarket-notification-outbox.service
sharemarket-notification-outbox.timer
/etc/index-paper/*.env
/etc/sharemarket-control/*.key
index_paper database tables/migrations
notifications_notificationoutbox/migration 0003
Index-avg/PAPER environment settings
Telegram environment names and dispatcher installation
```

## 7. BLOCKERS and WARNINGS

### BLOCKER — Index-avg PAPER is not deployed

Evidence: `/home/trader/Index-avg` is missing; app-local
`/home/trader/sharemarket-staging/app/Index-avg` is empty; no Index/control
units exist.
Impact: no PAPER runner, feed or recovery can operate.
Required action: deploy the reviewed source/config to an approved path with a
dedicated identity, after backup and approval.

### BLOCKER — Schema migrations are unapplied

Evidence: `index_paper` 0001–0004 and `notifications` 0003 are unapplied; index
tables and outbox table are missing.
Impact: Phase 15 APIs and outbox cannot work.
Required action: approve a maintenance window, take a verified backup, run
`migrate --plan`, then apply only the approved additive migrations.

### BLOCKER — ShareMarket and ST LIVE share the `trader` OS account

Evidence: `sharemarket.service` and `st-trader.service` both use
`User=trader`; ST `.env` is 600 trader-owned; `/home/trader` is traversable by
`trader`.
Impact: a ShareMarket compromise can read ST credentials/source and modify ST
files. The PAPER boundary is not isolated.
Required action: create separate least-privilege identities/groups, move
ShareMarket/PAPER ownership, and protect ST files before enabling PAPER.

### BLOCKER — No PAPER/control service accounts or units

Evidence: only `trader` exists; `/etc/index-paper`, `/etc/sharemarket-control`
and all Index/control/outbox units are missing.
Impact: the intended systemd-sole-supervisor architecture cannot operate.
Required action: provision approved users, directories, protected env files,
sockets and units.

### BLOCKER — Telegram is absent

Evidence: no Telegram variable names in the ShareMarket `.env`; no outbox
migration/table; no dispatcher unit/timer. Dispatcher source exists on disk.
Impact: centralized Telegram delivery is unavailable.
Required action: non-production credentials, migration, dispatcher unit/timer,
fake-provider and single-delivery tests.

### WARNING — Lock snapshot freshness

Evidence: snapshot metadata/files are 09:50 UTC; timer reports later runs.
Impact: operational lock view may be stale.
Required action: read-only inspect capture script/journal before relying on it.

### WARNING — Limited memory headroom

Evidence: 961 MiB RAM, 455 MiB available, 74.5 MiB swap used, 1 vCPU; Gunicorn
and journald are significant consumers.
Impact: adding feed, runner, control agents and notification worker without
measurement could cause memory pressure.
Required action: enable one component at a time and measure.

### WARNING — Backup strength

Evidence: no current pre-change DB backup; only old pre-pull/ST-monitor files;
restore not tested.
Impact: rollback is not yet certified.
Required action: backup and restore drill before migration/deployment.

## 8. Integration gap matrix

| Component | Existing implementation | VPS state | Classification |
|---|---|---|---|
| ShareMarket frontend | Local production build | `/var/www/sharemarket` served by Nginx; HTTPS 200 | VERIFIED SERVICE |
| Django backend | Local tests 647 | Gunicorn active; health 200; check clean | VERIFIED SERVICE; schema partial |
| ST LIVE | External ST engine | Inactive after session; no ST process observed; timer active | VERIFIED CURRENT STATE |
| ST telemetry | Timer + management command | Timers active; logs processed 0 at file-size offsets | VERIFIED |
| ST lock snapshot | Timer + command | Active; snapshot 09:50 UTC; later trigger ambiguity | WARNING |
| Index-avg PAPER | Local adapter/E2E | No source, no units, no tables, no settings | BLOCKER |
| Telegram | Local outbox/tests | No env, no table, no unit/timer | BLOCKER |
| Reconciliation helper | Local helper | No host installation | MISSING |
| Control agents | Local HMAC protocol | No users, keys, sockets or units | MISSING |
| Risk/ownership | Local RBAC/owner implementation | Same OS user; no PAPER owner config | BLOCKER |
| Recovery | Local single/two-index tests | No Linux runner process/recovery validation | BLOCKER |

## 9. ST LIVE safety findings

- **VERIFIED:** `st-trader.service` is inactive/dead at audit time with
  `MainPID=0`; no ST process was visible in `ps`/`pgrep`.
- **VERIFIED:** `st-trader.service` uses `Restart=on-failure`,
  `KillMode=control-group`, and telemetry drop-in with
  `ST_TELEMETRY_ENABLED=1`.
- **VERIFIED:** `st-market-session.timer` is active and the oneshot controller
  runs with `--execute`; it is the session authority.
- **VERIFIED:** `sharemarket.service` does not currently start/stop ST.
- **NOT VERIFIED:** ST journal output and active-market runtime.
- **BLOCKER:** same OS user as Django permits access to ST `.env`/source.
- **NO CHANGE:** ST was not started, stopped, restarted, modified or connected
  to Zerodha.

## 10. Index-avg PAPER readiness

**NOT READY.** No source, no units, no migrations, no ownership configuration.
The duplicate-supervision risk is latent because no runner exists on the host.
The target decision remains: systemd is sole runner supervisor; Django reads
status and uses the restricted PAPER control agent only; no `Popen` runner
launch in staged mode; ST remains under the existing market-session controller.

## 11. Telegram readiness

**NOT READY.** The outbox code and fake-provider tests exist locally, but the VPS
has no Telegram environment names, no outbox table, no installed dispatcher
unit/timer and no ST-to-outbox mapping. No Telegram message was sent.

## 12. Backup and rollback readiness

- Current DB is 8.1 MiB SQLite with WAL sidecars.
- No current pre-change backup was found; restore was not tested.
- Application rollback must not reverse `0004_ownership` with owned rows without
  export; keep additive tables if only application rollback.
- PAPER rollback must stop/disable PAPER/notification services only; never stop,
  restart or restore ST LIVE units/data.
- Nginx/TLS must not be changed for PAPER rollback.

## 13. Recommended implementation sequence

1. **P0 — Backup and identity isolation:** take verified DB backup; create
   separate `sharemarket`/`indexpaper`/control accounts and protect ST files;
   remove Django’s access to ST source and ST `.env`.
2. **P1 — Schema:** review `migrate --plan`; apply approved additive migrations;
   verify `showmigrations` and table creation.
3. **P2 — Index-avg PAPER:** install reviewed original source/adapter at an
   approved path; protected env files/socket; systemd feed/runner; Linux
   SIGTERM/SIGKILL/child/recovery tests.
4. **P3 — Telegram:** non-production credentials; outbox migration; dispatcher
   timer; fake-provider and once-only delivery tests; decide ST outbox wiring.
5. **P4 — ST control:** keep `dispatch_command` disabled until separately
   approved; preserve `st-market-session`; no ST restart in PAPER work.
6. **P5 — Dashboard/hardening:** LIVE/PAPER state labels, resource limits,
   logrotation, retention, backup drills.

## 14. Final readiness classification

**NOT READY FOR STAGING.**

Existing ShareMarket/HTTPS and ST monitoring timers are operating and verified.
The Phase 16 target is blocked by missing Index-avg artifacts, unapplied
migrations/missing tables, shared OS identity, missing PAPER/control/Telegram
units and identities, stale lock-snapshot warning and insufficient backup
evidence.

No production changes were made.
