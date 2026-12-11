# Deployment and rollback (prepared, NOT executed)

All commands below are for a later, explicitly approved deployment. Nothing in
this document was run against the VPS. Do not restart ST during market hours.

## 1. Preconditions

- ShareMarket and ST repositories have been reviewed and committed by you.
- You have a backup of the current ShareMarket deployment and of the current
  ST `scanner_FNO_reclaim_live-1min.py` and `order_manager.py`.
- Python on the ST host is compatible with the telemetry module. If it is 3.8,
  see `verification.md`; the module is written for 3.8+ but the Linux runtime
  has not been validated here.
- The ST and ShareMarket service accounts can read/write the chosen spool path.

## 2. Backups

```bash
STAMP=$(date -u +%Y%m%d-%H%M%S)
sudo cp -a /opt/sharemarket "/opt/sharemarket.backup-${STAMP}"
sudo install -d -m 700 /home/trader/backups/st-live-monitor
sudo cp -a /home/trader/STdailytouchzerodha/scanner_FNO_reclaim_live-1min.py \
  "/home/trader/backups/st-live-monitor/scanner_FNO_reclaim_live-1min.py.${STAMP}"
sudo cp -a /home/trader/STdailytouchzerodha/order_manager.py \
  "/home/trader/backups/st-live-monitor/order_manager.py.${STAMP}"
sha256sum /home/trader/STdailytouchzerodha/scanner_FNO_reclaim_live-1min.py \
          /home/trader/STdailytouchzerodha/order_manager.py
```

## 3. Deploy ShareMarket code

```bash
cd /opt/sharemarket
git fetch origin
git status --short
git log -1 --oneline
# Merge/pull only the reviewed commit, with your normal deployment process.
```

Backend:

```bash
cd /opt/sharemarket/backend
source .venv/bin/activate
pip install -r requirements.txt
python manage.py check
python manage.py migrate
```

Frontend:

```bash
cd /opt/sharemarket/frontend
npm ci
npm run typecheck
npm run build
```

## 4. Spool directory and ST telemetry switch

The telemetry publisher's default is:

```text
/home/trader/sharemarket-staging/data/st-telemetry
```

Create it and set ownership consistent with the ST process:

```bash
sudo install -d -o trader -g trader -m 700 \
  /home/trader/sharemarket-staging/data/st-telemetry
```

Add these to the **existing ST service environment** (for example an
`EnvironmentFile`), without changing trading logic:

```ini
ST_TELEMETRY_ENABLED=1
ST_TELEMETRY_DIR=/home/trader/sharemarket-staging/data/st-telemetry
```

Before the first enabled session, verify disabled mode first:

```bash
# with ST_TELEMETRY_ENABLED removed or 0
sudo -u trader /opt/sharemarket/backend/.venv/bin/python \
  -c "import sys; sys.path.insert(0, '/home/trader/STdailytouchzerodha'); import st_telemetry; print(st_telemetry.safe_emit(event_type='TEST'))"
```

Expected: `False`, no spool directory created, no worker started. Then enable
the environment and restart ST **only during an approved maintenance window,
never during active trading**.

## 5. Ingestion timer

Create `/etc/systemd/system/ingest-st-telemetry.service`:

```ini
[Unit]
Description=Ingest ST Daily Touch telemetry
After=network.target

[Service]
Type=oneshot
User=trader
Group=trader
WorkingDirectory=/opt/sharemarket/backend
Environment=DJANGO_SETTINGS_MODULE=config.settings.production
Environment=ST_TELEMETRY_DIR=/home/trader/sharemarket-staging/data/st-telemetry
ExecStart=/opt/sharemarket/backend/.venv/bin/python /opt/sharemarket/backend/manage.py ingest_st_telemetry --json
```

Create `/etc/systemd/system/ingest-st-telemetry.timer`:

```ini
[Unit]
Description=Run ST telemetry ingestion every 15 seconds

[Timer]
OnBootSec=15s
OnUnitActiveSec=15s
AccuracySec=2s
Unit=ingest-st-telemetry.service

[Install]
WantedBy=timers.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now ingest-st-telemetry.timer
sudo systemctl status ingest-st-telemetry.timer --no-pager
sudo journalctl -u ingest-st-telemetry.service -n 50 --no-pager
```

The ingestion command holds an `O_EXCL` lock, so timer overlap is rejected
rather than duplicating work.

## 6. Verification

```bash
# Spool exists and is not world-readable
sudo find /home/trader/sharemarket-staging/data/st-telemetry -maxdepth 1 -type f \
  -printf '%m %u:%g %f\n'

# Manual ingestion summary
sudo -u trader /opt/sharemarket/backend/.venv/bin/python \
  /opt/sharemarket/backend/manage.py ingest_st_telemetry --json

# Django check
cd /opt/sharemarket/backend
source .venv/bin/activate
python manage.py check
```

In the browser, sign in with a user holding `integration.view`, open
`/live/st-monitor`, and confirm:

- freshness is `LIVE` during scanning, `STALE` when heartbeats stop;
- orders show `SUBMITTED` separately from `CONFIRMED`;
- realised P&L is labelled broker-confirmed;
- no endpoint returns broker tokens;
- an invalid spool line is quarantined without stopping later ingestion.

## 7. Rollback

```bash
sudo systemctl disable --now ingest-st-telemetry.timer
sudo systemctl stop ingest-st-telemetry.service
```

Restore the previous ShareMarket release:

```bash
sudo systemctl stop sharemarket-api   # adjust to the real unit name
sudo rm -rf /opt/sharemarket
sudo mv /opt/sharemarket.backup-<STAMP> /opt/sharemarket
sudo systemctl start sharemarket-api
```

Restore the ST files from the backups made in step 2. Remove
`ST_TELEMETRY_ENABLED` from the ST service environment and restart ST only in an
approved non-trading window. Do not drop the new ShareMarket tables during a
live incident; they are additive and can remain while the timer is stopped.
