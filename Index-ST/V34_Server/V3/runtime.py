"""Dedicated Linux paper process. Nothing changes the host or another service."""
import os
import time
import json
from datetime import datetime, date, time as wall
from pathlib import Path
from zoneinfo import ZoneInfo
from contextlib import contextmanager

IST = ZoneInfo("Asia/Kolkata")
OPEN = wall(9,15)
CUTOFF = wall(14)
SQUARE = wall(15,25)
CLOSE = wall(15,30)


def pin_clock():
    os.environ["TZ"]="Asia/Kolkata"
    if hasattr(time,"tzset"):
        time.tzset()
        for epoch in (1767225600,1782864000):
            if datetime.fromtimestamp(epoch)!=datetime.fromtimestamp(epoch,IST).replace(tzinfo=None):
                raise RuntimeError("System tzdata missing or wrong. No paper session.")


def india(t):
    if t.tzinfo is None:
        raise ValueError("Expected aware server clock")
    return t.astimezone(IST)


def ticker_time(t,source=None):
    if t.tzinfo is None:
        # KiteTicker 5.1 uses datetime.fromtimestamp(epoch) in local process time.
        if source is not None:
            t=t.replace(tzinfo=source)
        else:
            return datetime.fromtimestamp(t.timestamp(),IST)
    return india(t)


def state_dir():
    return Path(os.environ.get("V3_STATE_DIR","/var/lib/st-v34"))


def database():
    return state_dir()/"v34.sqlite3"


def calendar():
    return Path(os.environ.get("V3_SESSIONS","/etc/st-v34/sessions.txt"))


def approved(now,path=None):
    local=india(now)
    days={date.fromisoformat(x.strip()) for x in (path or calendar()).read_text(encoding="utf-8-sig").splitlines()
          if x.strip() and not x.strip().startswith("#")}
    return local.weekday()<5 and local.date() in days and wall(9,5)<=local.time()<CLOSE


@contextmanager
def singleton(name):
    import fcntl
    state_dir().mkdir(mode=0o700,parents=True,exist_ok=True)
    with (state_dir()/(name+".lock")).open("a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Duplicate paper process refused") from None
        yield


def daily_pair(now):
    key=os.environ["KITE_API_KEY"].strip()
    path=os.getenv("KITE_ACCESS_TOKEN_FILE")
    if path:
        raw=Path(path).read_text(encoding="utf-8-sig").strip()
        if raw.startswith("{"):
            obj=json.loads(raw)
            if obj.get("date",str(india(now).date()))!=str(india(now).date()) or obj.get("api_key",key)!=key:
                raise ValueError("Token date or app mismatch")
            raw=obj["access_token"]
    else:
        raw=os.environ["KITE_ACCESS_TOKEN"]
    if not all(v and not any(c.isspace() for c in v) for v in (key,raw)):
        raise ValueError("Missing daily connection settings")
    return key,raw
