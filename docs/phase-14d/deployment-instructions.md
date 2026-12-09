# ST Integration Adapter — Deployment Instructions

**Nothing in this document has been executed. No server was accessed or modified.**

## 0. Preconditions (operator-verified, not automated)

- ST continues to run under `st-trader.service`; leave it alone.
- Server has ≥ 100 MB free disk for the spool and retains 500 snapshots.
- `st-integration` OS user/group does **not** yet exist (create at deployment time).
- You have approval for the deployment step; Phase 14D did not perform it.

## 1. Create the integration user

```bash
sudo useradd --system --home /var/lib/st-integration --shell /usr/sbin/nologin st-integration
sudo groupadd --system st-read
sudo usermod -aG st-read st-integration
```

## 2. Grant read-only access to the allowlisted files only

```bash
sudo chgrp st-read /home/trader/STdailytouchzerodha/tool_positions_today.json \
                    /home/trader/STdailytouchzerodha/broker_duplicate_today.json \
                    /home/trader/STdailytouchzerodha/closed_trades_today.json \
                    /home/trader/STdailytouchzerodha/ip_state.json
sudo chmod 640 /home/trader/STdailytouchzerodha/{tool_positions_today,broker_duplicate_today,closed_trades_today}.json
sudo chmod 640 /home/trader/STdailytouchzerodha/ip_state.json
sudo chmod 750 /home/trader/STdailytouchzerodha
```

Do **not** change `tokens/` permissions — the adapter must stay locked out.

## 3. Spool directory

```bash
sudo install -d -o st-integration -g st-integration -m 750 /var/lib/st-integration
```

## 4. Install the adapter code (separate from Django)

```bash
sudo install -d -o root -g root -m 755 /opt/st-integration
sudo rsync -a integration_adapter/ /opt/st-integration/integration_adapter/
```

The adapter has no third-party dependencies; any Python 3.11+ interpreter works.

## 5. One-shot service + timer

`/etc/systemd/system/st-integration-adapter.service`

```ini
[Unit]
Description=ST read-only integration snapshot collector
After=st-trader.service

[Service]
Type=oneshot
User=st-integration
Group=st-integration
WorkingDirectory=/opt/st-integration
Environment="ST_DIR=/home/trader/STdailytouchzerodha"
Environment="ST_SPOOL_DIR=/var/lib/st-integration"
ExecStart=/usr/bin/python3 -m integration_adapter.collect --once
ReadOnlyPaths=/home/trader/STdailytouchzerodha
ReadWritePaths=/var/lib/st-integration
ProtectSystem=strict
ProtectHome=read-only
PrivateTmp=true
NoNewPrivileges=true
RestrictAddressFamilies=AF_UNIX
```

`/etc/systemd/system/st-integration-adapter.timer`

```ini
[Unit]
Description=Collect ST integration snapshot every 15s

[Timer]
OnBootSec=30s
OnUnitActiveSec=15s
AccuracySec=2s

[Install]
WantedBy=timers.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now st-integration-adapter.timer
```

This is additive. It does **not** restart or modify `st-trader`, `st-market-session.service`, or
`st-market-session.timer`.

## 6. Verify read-only isolation

```bash
sudo -u st-integration cat /home/trader/STdailytouchzerodha/tokens/access_token.json   # must fail
sudo -u st-integration cat /home/trader/STdailytouchzerodha/tool_positions_today.json  # must succeed
ls -l /var/lib/st-integration/latest.json
```

## 7. Django-side ingest

```bash
cd /opt/sharemarket/backend
.venv/bin/python manage.py ingest_st_snapshot --spool /var/lib/st-integration --endpoint st-local
```

Add to cron or a timer (5–15 s) once read-only operation is confirmed. No Celery required.

## 8. Health and failure recovery

| Symptom | Check | Action |
|---|---|---|
| No `latest.json` | `systemctl status st-integration-adapter` | Inspect journal; verify permissions |
| `degraded` lists a source | `ls -l` that file | ST may not have written it yet |
| Ingest rejects sequence | `latest.json` sequence vs DB | Adapter restarted with a fresh spool — investigate before accepting |
| Snapshot stale | `captured_at_utc` age | Check timer; check ST |
| Disk growth | `du -sh /var/lib/st-integration` | Retention default 500; lower `ST_ADAPTER_RETAIN` |

**Never** delete ST runtime files to fix the adapter. Delete only old spool snapshots.

## 9. Rollback

```bash
sudo systemctl disable --now st-integration-adapter.timer
sudo rm -rf /var/lib/st-integration
```

Django keeps its already-ingested read-only records; ST is unaffected at every step.
