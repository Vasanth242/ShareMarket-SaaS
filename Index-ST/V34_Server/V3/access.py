"""Use the OS trust store in addition to the Requests defaults. Never disable verification."""
import os,ssl
from pathlib import Path
from requests.adapters import HTTPAdapter


class Trusted(HTTPAdapter):
    def init_poolmanager(self,*args,**kwargs):
        super().init_poolmanager(*args,ssl_context=ssl.create_default_context(),**kwargs)


def pair(telegram=False):
    if telegram:
        return os.environ["TELEGRAM_BOT_TOKEN"],os.environ["TELEGRAM_CHAT_ID"]
    from .runtime import daily_pair,IST
    from datetime import datetime
    return daily_pair(datetime.now(IST))


def send(session,key,method,**payload):
    import re
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+",key):
        raise ValueError("Invalid bot configuration")
    r=session.post("https://api.telegram.org/bot"+key+"/"+method,json=payload,timeout=8,allow_redirects=False)
    if r.status_code!=200:
        raise RuntimeError("Telegram request failed")
    data=r.json()
    if data.get("ok") is not True:
        raise RuntimeError("Telegram request rejected")
    return data["result"]
