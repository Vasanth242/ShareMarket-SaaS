"""Post-close native history. Never synthesize missing minutes."""
from datetime import timedelta
import time
from .engine import stamp

def archive(j,api,pause=time.sleep):
    db=j.db
    db.executescript("""
    CREATE TABLE IF NOT EXISTS candles(day,token,interval,t,o,h,l,c,v,oi,PRIMARY KEY(day,token,interval,t));
    CREATE TABLE IF NOT EXISTS coverage32(day,token,interval,received,expected,PRIMARY KEY(day,token,interval));
    """)
    start=stamp(j.day+"T09:15:00")
    end=start+timedelta(minutes=375)
    tasks=[(tok,step) for tok, in db.execute(
        "select token from archive_list where day=? union select token from universe where day=? and side='SPOT'",(j.day,j.day))
        for step in (1,5)]
    for attempt in range(2):
        missing=[]
        for tok,step in tasks:
            interval="minute" if step==1 else "5minute"
            pause(1.1)
            try:
                rows=api.historical_data(tok,start.replace(tzinfo=None),end.replace(tzinfo=None),interval,oi=True)
                values=[]
                for r in rows:
                    t=stamp(r["date"])
                    if start<=t<end and t.minute%step==0 and not t.second:
                        values.append((j.day,tok,interval,t.isoformat(),r["open"],r["high"],r["low"],r["close"],r.get("volume"),r.get("oi")))
            except Exception as exc:
                j.rec.log(end,"archive_error_"+type(exc).__name__,tok)
                if getattr(exc,"code",0)==403 or type(exc).__name__=="TokenException":
                    db.commit()
                    return
                if getattr(exc,"code",0)==429: pause(10)
                values=[]
            with db:
                db.executemany("replace into candles values(?,?,?,?,?,?,?,?,?,?)",values)
                count=db.execute("select count(*) from candles where day=? and token=? and interval=?",(j.day,tok,interval)).fetchone()[0]
                db.execute("replace into coverage32 values(?,?,?,?,?)",(j.day,tok,interval,count,375//step))
            if count!=375//step: missing.append((tok,step))
        tasks=missing
