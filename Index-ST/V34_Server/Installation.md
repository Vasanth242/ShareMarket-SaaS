# V3.4 M11 upgrade

Use a fresh /opt/st-v34 directory. Stop any previous Index ST timer, paper process and relay before enabling this edition. Leave unrelated trading services alone. Reuse an existing stpaper account if present. Review the new sessions file and authorized token source. Do not copy an old state directory or configure V3_STATE_DIR to point to a previous release.

# ST Bounce V3 | Linux paper pilot

Only send this package to the server operator. It contains no local credentials, accounts, databases or sessions. The paper process uses only market data, profile verification and an independent SQLite journal. No order placement or login automation. Do not mount or replace the existing stock trading application. First run requires supervision. Keep the laptop engine and relay stopped.

## 1. Prerequisites and isolation

Recommended host is Linux with systemd, Python 3.11 or 3.12 with venv, current CA certificates, system tzdata, SQLite JSON support, an NTP-synchronized clock and a local persistent disk. Confirm existing Kite subscription/connection capacity. Use a separate stpaper system user and an empty /opt/st-v34 directory. The following example assumes Debian/Ubuntu and a fresh installation. Review paths first. Do not overwrite any existing configuration or database.

From the extracted folder containing this file and the V3 and deploy directories:

    id stpaper >/dev/null 2>&1 || sudo useradd --system --user-group --home-dir /var/lib/st-v34 --shell /usr/sbin/nologin stpaper
    sudo install -d -m 755 /opt/st-v34
    sudo cp -R V3 deploy requirements.txt README.md /opt/st-v34/
    cd /opt/st-v34
    sudo python3 -m venv .venv
    sudo .venv/bin/python -m pip install -r requirements.txt
    sudo install -d -m 750 -o root -g stpaper /etc/st-v34
    sudo install -m 600 deploy/kite.env.example /etc/st-v34/kite.env
    sudo install -m 600 deploy/telegram.env.example /etc/st-v34/telegram.env
    sudo install -m 640 -g stpaper deploy/sessions.example /etc/st-v34/sessions.txt
    sudo -u stpaper sh deploy/verify.sh

Verify requires passing tests on Linux, unit validation and clock sync. Check any skipped tests. The package was tested on Windows with simulated zones. Linux lock, native tzset, systemd and broker streaming must be checked on the actual server.

## 2. Daily authentication and approved dates

The server's existing login process remains responsible for authentication. Use sudoedit to set KITE_API_KEY in /etc/st-v34/kite.env. Point KITE_ACCESS_TOKEN_FILE at the daily token file. This file must be readable by stpaper without making it public. The units protect home directories, so use a separate restricted location under /etc/st-v34 or /run. The supported format is plain token text or JSON with top-level access_token. Prefer dated JSON such as

    {"date":"2026-12-28","access_token":"REPLACE_LOCALLY"}

Use the actual IST session date. The existing login job should publish a new file via atomic replacement before 09:10 IST with owner root, group stpaper and mode 0640. Ensure these permissions survive replacement. The API key must match that session. An optional api_key in JSON is checked. Alternatively omit the file variable and refresh KITE_ACCESS_TOKEN in the private environment file before startup. Do not store API secrets, PINs, TOTP seeds or passwords here. Do not commit credentials. Startup validates the profile. A rejected token requires operator intervention. The running process will not silently change accounts mid-session.

Use sudoedit /etc/st-v34/sessions.txt to list exchange-approved regular session dates, one YYYY-MM-DD per line in India time. No dates are enabled by default. Enter only upcoming confirmed session dates. Do not add holiday, weekend or special sessions. Use common regular sessions for both exchanges. No real orders are supported.

Use sudoedit /etc/st-v34/telegram.env to supply TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID for the authorized destination only. Systemd reads these settings separately from the other application's environment. The optional relay sends all unsent outbox rows, including backlog, and retries on errors. Interrupted acknowledgements can duplicate a message. Run a single relay only.

## 3. Install after review

    cd /opt/st-v34
    sudo install -m 644 deploy/st-v34.service deploy/st-v34.timer deploy/st-v34-relay.service /etc/systemd/system/
    sudo systemctl daemon-reload
    sudo systemctl enable --now st-v34.timer
    sudo systemctl enable --now st-v34-relay.service
    systemctl list-timers st-v34.timer
    sudo journalctl -u st-v34.service -u st-v34-relay.service -f

The second enable command authorizes real Telegram delivery. Omit it for local logs only. The timer may run immediately after a missed schedule. Only approved regular days between 09:05 and 15:30 IST are admitted. For a supervised late start on such a day use sudo systemctl start st-v34.service. Do not enable the engine itself at boot. To pause the pilot use sudo systemctl disable --now st-v34.timer st-v34-relay.service then sudo systemctl stop st-v34.service. The engine is designed to archive history after 15:30 IST and exit.

## 4. Timing and verification

The timer uses 03:40 UTC on weekdays, always 09:10 IST. The server may display the next trigger in its own local zone. The service uses Asia/Kolkata only inside its own process. This leaves other applications and /etc/localtime unchanged. Journal event times include +05:30. Broker history uses Indian wall time, SDK epoch-based ticks are converted to IST, and UTC/session-day conversions are tested across winter and summer. No market ticks are accepted before 09:15. The first regular five-minute bar closes at 09:20. Fresh entries stop at 15:00. At 15:25 outstanding exits latch until fresh bids. The close report runs at 15:30. A stale or inaccurate machine clock will affect freshness checks regardless of timezone.

Expect a PAPER authentication alert and then an all-indices tick confirmation once all three spot feeds are current. If either is missing inspect the service logs. No current feed can mean missing permissions, invalid session, outdated system time, a holiday or a network failure. Review the first breakout, selected contract, matching option candle, fills at ask and bid, premium risk, both stop triggers and end-of-day journal. Supervise at least one full session. A disconnected interval cannot be replayed as actual live fills. Missing history can delay or reject entries and missed stops cannot be reconstructed. Primary fills require sufficient displayed top quantity.

See README.md for the primary three-lot rules and reporting.

## 5. Storage and recovery

Data lives under /var/lib/st-v34. Preserve v34.sqlite3 and any WAL files. Use SQLite online backup for a running service. Never reset a journal to bypass unresolved exits. Review reports/YYYY-MM-DD/paper_trades.csv for the primary book and YYYY-MM-DD-policies.csv for comparisons after a normal close with trades. A report can also be exported manually to a new filename:

    cd /opt/st-v34
    sudo -u stpaper .venv/bin/python -B -m V3.report 2026-12-28 /var/lib/st-v34/review-2026-12-28.csv

Locks prevent duplicate local workers sharing this directory. They cannot detect other machines. On interruption, primary pending setups persist and paper positions resume from the last saved same-day snapshot. Systemd retries failed processes. The timer also runs a guarded check two minutes after boot. Verify the services after a reboot and start manually if needed. Prior-day unresolved positions block the next session. Report errors to the owner without forwarding secrets or raw credentials.
