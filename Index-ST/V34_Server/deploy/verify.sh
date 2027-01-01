#!/bin/sh
set -eu
cd /opt/st-v34
.venv/bin/python -B -m unittest V3.test_v3 V3.test_server V3.test_research V3.test_desk -v
.venv/bin/python -B -c "import kiteconnect,sqlite3; assert sqlite3.connect(':memory:').execute('select json_valid(?)', ('{}',)).fetchone()[0]"
systemd-analyze verify deploy/st-v34.service deploy/st-v34.timer deploy/st-v34-relay.service
systemd-analyze calendar 'Mon..Fri *-*-* 03:40:00 UTC'
test "$(timedatectl show -p NTPSynchronized --value)" = yes || { echo 'Check clock synchronization before enabling'; exit 1; }
echo 'Offline checks passed. Services have not been started by this script.'
