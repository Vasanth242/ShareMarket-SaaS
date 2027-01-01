"""Optional explicit relay. The market data process never contacts Telegram."""
from .runtime import database, singleton, pin_clock
import argparse,os,sqlite3,time
from pathlib import Path


def deliver(db,send):
    for seq,body in db.execute("SELECT seq,body FROM outbox WHERE sent=0 ORDER BY seq").fetchall():
        if not send(body):
            return False
        with db:
            db.execute("UPDATE outbox SET sent=1 WHERE seq=?",(seq,))
    return True


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--send-paper-alerts",action="store_true",required=True)
    parser.parse_args()
    import requests
    while not database().exists():
        time.sleep(3)
    db=sqlite3.connect(database().resolve().as_uri()+"?mode=rw",uri=True)
    from .access import Trusted,pair,send as call
    key,chat=pair(True)
    session=requests.Session()
    session.mount("https://",Trusted())
    def send(text):
        try:
            return bool(call(session,key,"sendMessage",chat_id=chat,text=text))
        except Exception:
            print("Paper alert delivery failed. Retrying in 15 seconds.",flush=True)
            return False
    while True:
        time.sleep(1 if deliver(db,send) else 15)


if __name__=="__main__":
    pin_clock()
    with singleton("relay"):
        main()
