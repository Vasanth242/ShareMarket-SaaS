"""Market data only, restricted to operator-approved regular IST sessions."""
import argparse, logging, signal
from .runtime import pin_clock, ticker_time, india, approved, singleton, database, OPEN, CLOSE
from datetime import datetime,timedelta
from pathlib import Path
import os,queue,time,threading
from .engine import IST, STEP, stamp
from .journal import Journal
from .bars import completed
from .research import Recorder
from .desk import Desk
from .archive import archive

SYMBOLS={"NIFTY":("NSE","NIFTY 50"),"BANKNIFTY":("NSE","NIFTY BANK"),"SENSEX":("BSE","SENSEX")}


def bucket(t):
    t=india(t)
    return t.replace(minute=t.minute//5*5,second=0,microsecond=0)


def history_worker(api,jobs,events,stop):
    while not stop.is_set():
        try:
            token,start,end=jobs.get(timeout=.5)
        except queue.Empty:
            continue
        try:
            rows=api.historical_data(token,start.replace(tzinfo=None),end.replace(tzinfo=None),"5minute")
            events.put(("history",(token,end,rows)))
        except Exception as error:
            if type(error).__name__=="TokenException" or getattr(error,"code",0)==403:
                events.put(("auth_failed",None))
                return
            if getattr(error,"code",0)==429 or "too many" in str(error).lower():
                stop.wait(10)
            events.put(("history",(token,end,[])))
        stop.wait(1.1)


class Adapter:
    def __init__(self,journal,spots,jobs):
        self.journal,self.spots,self.jobs=journal,spots,jobs
        self.fetched={}
        self.requested={}
        self.connected=False
        self.last_spot={}


    def request(self,token,end,now):
        if self.fetched.get(token)==end or token in self.requested:
            return
        self.requested[token]=now
        start=end.replace(hour=9,minute=15)-timedelta(days=7)
        self.jobs.put((token,start,end))

    def monitor(self,now):
        now=india(now)
        required=set(self.spots)
        if hasattr(self.journal,"desk"):
            desk=self.journal.desk
            desk.clock(now)
            for p in desk.books.values():
                tok=p["token"]
                required.add(tok)
                if "oh" not in p:
                    self.request(tok,bucket(now),now)
        for e in self.journal.engines.values():
            e.clock(now)
            for b in e.s["setup"].values():
                if "opt" in b:
                    tok=b["opt"]["token"]
                    required.add(tok)
                    if str(tok)+"|"+b["mark"] not in e.s["lows"]:
                        self.request(tok,bucket(now),now)
            for p in e.s["records"].values():
                required.add(p["token"])
                if p["pt"]=="PT3" and p["trail"] and not p.get("complete"):
                    self.request(p["token"],bucket(now),now)
        return required

    def history(self,token,end,rows,now):
        end,now=india(end),india(now)
        self.requested.pop(token,None)
        if not rows or end!=bucket(now):
            if hasattr(self.journal,"rec"): self.journal.rec.log(now,"missing_or_late_history",token)
            return
        try:
            if token in self.spots:
                b=completed(rows,end)
                self.journal.engines[self.spots[token]].bar(end-STEP,b)
                if hasattr(self.journal,"desk"):
                    self.journal.desk.bar(self.spots[token],end-STEP,b,now)
                if hasattr(self.journal,"rec"): self.journal.rec.history(token,end,rows,now,b)
            else:
                if hasattr(self.journal,"desk"):
                    self.journal.desk.history(token,rows,now)
                for e in self.journal.engines.values():
                    marks={z["mark"] for z in e.s["setup"].values() if z.get("opt",{}).get("token")==token}
                    for row in rows:
                        t=stamp(row["date"])
                        if t.isoformat() in marks:
                            e.option_bar(token,t,row,now)
                    if any(p["token"]==token and p["pt"]=="PT3" and p["trail"] for p in e.s["records"].values()):
                        b=completed(rows,end)
                        e.option_bar(token,end-STEP,b,now)
                        if hasattr(self.journal,"rec"):
                            self.journal.db.execute("insert into option_st values(?,?,?,?)",(self.journal.day,token,now.isoformat(),b["direction"]))
            if token not in self.spots and hasattr(self.journal,"rec"): self.journal.rec.history(token,end,rows,now)
            if hasattr(self.journal,"desk") and any(p["token"]==token and "oh" not in p for p in self.journal.desk.books.values()):
                return
            self.fetched[token]=end
        except (ValueError,TypeError,KeyError,ArithmeticError):
            if hasattr(self.journal,"rec"): self.journal.rec.log(now,"invalid_history",token)
            print("Unavailable or incomplete history",token,end.strftime("%H:%M"))

    def tick(self,tick,now):
        token=tick["instrument_token"]
        raw=tick.get("exchange_timestamp")
        if not raw or not self.connected:
            if hasattr(self.journal,"rec"): self.journal.rec.log(now,"no_timestamp_or_disconnected",token)
            return
        # KiteTicker decodes exchange epoch seconds into naive host-local datetime.
        now=india(now)
        t=ticker_time(raw)
        if not OPEN<=t.time()<CLOSE or not OPEN<=now.time()<CLOSE or not 0<=(now-t).total_seconds()<=3 or t.date()!=now.date():
            if hasattr(self.journal,"rec"): self.journal.rec.log(now,"stale_or_wrong_date",token)
            return
        if hasattr(self.journal,"rec"): self.journal.rec.tick(tick,t,now)
        if hasattr(self.journal,"desk"):
            self.journal.desk.tick(tick,t,now,self.spots)
        if token in self.spots:
            e=self.journal.engines[self.spots[token]]
            self.last_spot[token]=t
            e.spot(t,float(tick["last_price"]))
        else:
            if hasattr(self,"strategy_tokens") and token not in self.strategy_tokens:
                return
            def price(side):
                levels=(tick.get("depth") or {}).get(side) or []
                return levels[0].get("price") if levels and levels[0].get("quantity",0)>0 else None
            for e in self.journal.engines.values():
                e.quote(token,t,price("buy"),price("sell"),now)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--paper",action="store_true",required=True)
    parser.add_argument("--session",help="Optional additional guard YYYY-MM-DD IST")
    args=parser.parse_args()
    now=datetime.now(IST)
    if not approved(now) or args.session and args.session!=str(now.date()):
        print("No approved regular IST session at this time.")
        return
    args.session=str(now.date())
    from kiteconnect import KiteConnect,KiteTicker
    from twisted.internet import reactor
    from .access import Trusted,pair
    try:
        key,access=pair()
        api=KiteConnect(api_key=key,access_token=access,timeout=4)
        api.reqsession.mount("https://",Trusted())
        if not api.profile().get("user_id"):
            raise RuntimeError("Login unavailable")
        master=api.instruments()
    except Exception:
        import sqlite3
        with sqlite3.connect(database()) as db:
            db.execute("create table if not exists outbox(seq INTEGER PRIMARY KEY, body TEXT, sent INTEGER DEFAULT 0)")
            db.execute("create table if not exists announcements(id TEXT PRIMARY KEY)")
            if db.execute("insert or ignore into announcements values(?)",(args.session+"-startup-error",)).rowcount:
                db.execute("insert into outbox(body) values(?)",("PAPER • "+args.session+" | Startup failed. Check credentials and connection.",))
        raise
    spots={}
    for name,(exchange,symbol) in SYMBOLS.items():
        row,=[r for r in master if r["exchange"]==exchange and r["tradingsymbol"]==symbol]
        spots[int(row["instrument_token"])]=name
    store=Journal(database(),now.date(),master)
    events,jobs,stop=queue.Queue(),queue.Queue(),threading.Event()
    rec=Recorder(store,spots,master)
    desk=Desk(store)
    store.db.executescript(Path(__file__).with_name("feed_policy.sql").read_text(encoding="utf8"))
    desk.catch_up()
    a=Adapter(store,spots,jobs)
    store.save()
    store.announce("start","PAPER • "+args.session+" IST - Authentication and instruments verified. Awaiting live ticks.")
    a.strategy_tokens=set()
    ws=KiteTicker(key,access)
    ws.on_ticks=lambda _,ticks: events.put(("ticks",ticks))
    ws.on_connect=lambda *_:events.put(("connection",True))
    ws.on_close=lambda *_:events.put(("connection",False))
    ws.on_error=lambda *_:events.put(("connection",False))
    subscribed=set()
    worker=threading.Thread(target=history_worker,args=(api,jobs,events,stop),daemon=True)
    worker.start()
    exiting=threading.Event()
    signal.signal(signal.SIGTERM,lambda *_:exiting.set())
    ws.connect(threaded=True)
    last=0
    connected_at=time.monotonic()
    last_health=0
    last_monitor=0
    try:
        while True:
            try:kind,data=events.get(timeout=.2)
            except queue.Empty:kind,data=None,None
            now=datetime.now(IST)
            if exiting.is_set() or str(now.date())!=args.session or now.time()>=CLOSE:
                break
            if kind=="connection":
                rec.log(now,"connected" if data else "disconnected")
                desk.reset()
                if data and getattr(a,"lost",False):
                    desk.alerts.append("PAPER • Feed restored | "+now.strftime("%H:%M:%S IST"))
                a.lost=not data
                a.connected=data
                a.last_spot.clear()
                connected_at=time.monotonic()
                if not data:
                    store.announce("gap-"+now.strftime("%H%M"),"PAPER - Feed interruption "+now.isoformat()+". Review any open simulated positions.")
                subscribed.clear()
                a.fetched.clear()
                a.requested.clear()
                print("Market feed connected" if data else "Data gap, entries suspended")
                for e in store.engines.values():
                    for pt in list(e.s["setup"]):
                        e.cancel(pt,now,"FEED_RESET")
                    e.s["bar"]=None
                    e.s["spot"]=None
                    if e.s["records"]:
                        e.note("PT2",now,"DATA_GAP",reason="Review open positions")
            elif kind=="ticks":
                for tick in data:
                    a.tick(tick,now)
            elif kind=="history" and a.connected:
                a.history(*data,now)
            mono=time.monotonic()
            if mono-last_health>=5:
                last_health=mono
                if now.time()>=OPEN and now.strftime("%H:%M:%S")>="09:15:30":
                    missing=[name for tok,name in spots.items() if tok not in a.last_spot or (now-a.last_spot[tok]).total_seconds()>30]
                    if now.strftime("%H:%M:%S")>="09:20:30" and (now-bucket(now)).total_seconds()>30:
                        stale=[name for tok,name in spots.items() if a.fetched.get(tok)!=bucket(now)]
                        if stale:
                            store.announce("history-"+now.strftime("%H%M")[:3],"PAPER - Delayed 5-minute history for "+", ".join(stale)+" at "+now.isoformat())
                    if not missing:
                        store.announce("ticks","PAPER - Fresh ticks received for all three indices - "+now.isoformat())
                    elif mono-connected_at>45:
                        print("Missing fresh ticks",missing,now.isoformat())
                        store.announce("stale-"+now.strftime("%H%M")[:3],"PAPER - Missing fresh ticks "+", ".join(missing)+" - "+now.isoformat())
                        if len(missing)==len(spots):
                            store.announce("halt-"+now.strftime("%H%M"),"PAPER • All spot feeds unavailable. Monitor stopping.")
                            raise RuntimeError("No current data")
            if mono-last_monitor<.15 and not store.pending and not desk.events and kind not in ("connection","auth_failed"):
                continue
            last_monitor=mono
            if kind=="auth_failed":
                rec.log(now,"authentication_failed")
                store.announce("auth","PAPER • Authentication failed. Monitoring stopped.")
                raise SystemExit(77)
            a.strategy_tokens=a.monitor(now)
            needed=a.strategy_tokens|rec.extra
            if a.connected:
                if now.strftime("%H:%M")>="09:20":
                    for token in spots:
                        a.request(token,bucket(now),now)
                add=needed-subscribed
                if add:
                    def subscribe(tokens):
                        ws.subscribe(tokens)
                        ws.set_mode(ws.MODE_FULL,tokens)
                    reactor.callFromThread(subscribe,list(add))
                    subscribed.update(add)

            if store.pending or desk.events or desk.alerts or time.monotonic()-last>=1:
                store.save()
                last=time.monotonic()
    finally:
        stop.set()
        rec.log(datetime.now(IST),"stopped")
        store.save()
        end=datetime.now(IST)
        if str(end.date())==args.session and end.time()>=CLOSE:
            desk.finish()
            from .report import export
            export(store.db,args.session,database().parent/(args.session+"-policies.csv"))
        print(store.summary())
        reactor.callFromThread(ws.close)
        if str(end.date())==args.session and end.strftime("%H:%M")>="15:30":
            print("Saving native candles. Keep this process open.")
            worker.join(timeout=10)
            archive(store,api)
        store.db.close()
        if str(end.date())==args.session and end.time()>=CLOSE:
            from .analysis import main as generate_reports
            generate_reports(args.session)


if __name__=="__main__":
    try:
        pin_clock()
        logging.disable(logging.CRITICAL)
        with singleton("engine"):
            main()
    except Exception as exc:
        if type(exc).__name__=="TokenException" or getattr(exc,"code",0)==403: raise SystemExit(77) from None
        raise SystemExit(f"Paper session halted ({type(exc).__name__}). Check data and journal.") from None
