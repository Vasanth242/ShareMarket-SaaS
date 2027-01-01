"""M11 paper desk. Prices in paise except spot and report totals."""
from datetime import date, timedelta
import json
from .engine import STEP, stamp, paisa, contract, NAMES

def cash(p):
    return f"₹{p/100:,.2f}"

def risk(p, price):
    amount=(price-p["stop"])*p["size"]
    return f"{cash(amount)}/lot | {cash(3*amount)} total (3 × {p['size']})"

def stops(p):
    return f"SL  Spot {p['opposite']:,.2f} | Option {cash(p['stop'])}"

def setup(p):
    t=stamp(p["mark"])
    sign=">" if p["d"]==1 else "<"
    title="Re-entry" if p["reentry"] else "Updated" if p["replaced"] else "Setup"
    touch="Exact ST" if p["gap"]<=0 else f"Cushion {p['gap']:.2f}/{p['limit']:.2f} pts"
    wait=f" • Observe to {stamp(p['ready']):%H:%M}" if p["observe"] else ""
    est=p["oh"]+paisa(p["tick"])
    return (f"PAPER • {p['symbol']} | Exp {p['expiry']}\n"
            f"{t:%d %b %Y} | {t:%H:%M}–{t+STEP:%H:%M} IST | ST {p['st']:,.2f}\n"
            f"{title} • {touch}{wait}\n"
            f"Spot H {p['hi']:,.2f}  L {p['lo']:,.2f}\n"
            f"Option H {cash(p['oh'])}  L {cash(p['ol'])}\n"
            f"WAIT  Spot {sign} {p['level']:,.2f} AND option > {cash(p['oh'])}\n"
            f"{stops(p)}\nEst. risk at {cash(est)} before costs\n{risk(p,est)}")

def totals(p):
    buy=p["entry"]*3*p["size"]/100
    sell=sum(x["price"]*x["lots"] for x in p["sales"])*p["size"]/100
    charges=round((20*(1+len(p["sales"]))+(buy+sell)*
                   ((.000325 if p["name"]=="SENSEX" else .0003553)+.000001))*1.18
                  +sell*.0015+buy*.00003,2)
    slip=3*p["size"]  # additional INR 1 per unit round trip stress
    return dict(gross=round(sell-buy,2),fees=charges,slip=slip,net=round(sell-buy-charges-slip,2))

class Desk:
    def __init__(self,j):
        self.j=j
        self.db=j.db
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS retry_state(day PRIMARY KEY,state);
        CREATE TABLE IF NOT EXISTS paper_state(day PRIMARY KEY,state);
        CREATE TABLE IF NOT EXISTS paper_events(seq INTEGER PRIMARY KEY,day,name,model,t,kind,payload);
        CREATE TABLE IF NOT EXISTS archive_list(day,token,PRIMARY KEY(day,token));
        """)
        row=self.db.execute("select day,state from paper_state order by day desc limit 1").fetchone()
        self.books=json.loads(row[1]) if row else {}
        if row and row[0]!=j.day:
            if any(p.get("entry") and p["model"]=="M11" for p in self.books.values()):
                raise RuntimeError("Reconcile open prior paper positions")
            self.books={}
        pending=self.db.execute("select state from retry_state where day=?",(j.day,)).fetchone()
        self.retries=json.loads(pending[0]) if pending else {}
        self.spot={}
        self.quote={}
        self.end={}
        self.previous={n+"-"+m:stamp(t) for n,m,t in self.db.execute(
            "select name,model,max(t) from paper_events where day=? and kind in ('CLOSE','CANCEL') group by name,model",(j.day,))}
        self.events=[]
        self.validated={n:stamp(t)+STEP for n,t in self.db.execute(
            "select name,max(t) from signals where day=? group by name",(j.day,))}
        self.alerts=[]
        j.rec.extra.update(k for k, in self.db.execute("select token from archive_list where day=?",(j.day,)))
        j.desk=self

    def catch_up(self):
        # If Friday or month end was closed, send the missed period on next start.
        today=date.fromisoformat(self.j.day)
        row=self.db.execute("select max(day) from paper_state where day<?",(self.j.day,)).fetchone()[0]
        if not row: return
        prev=date.fromisoformat(row)
        for key,title,start,changed in [
            ("week","Weekly",prev-timedelta(days=prev.weekday()),prev.isocalendar()[:2]!=today.isocalendar()[:2]),
            ("month","Monthly",prev.replace(day=1),prev.month!=today.month or prev.year!=today.year)]:
            if changed:
                with self.db:
                    if self.db.execute("insert or ignore into announcements values(?)",(row+"-"+key,)).rowcount:
                        self.db.execute("insert into outbox(body) values(?)",(self.summary(str(start),title,row),))

    def save(self):
        self.db.execute("replace into retry_state values(?,?)",(self.j.day,json.dumps(self.retries)))
        self.db.execute("replace into paper_state values(?,?)",(self.j.day,json.dumps(self.books)))
        self.db.executemany("insert into paper_events(day,name,model,t,kind,payload) values(?,?,?,?,?,?)",self.events)
        self.db.executemany("insert into outbox(body) values(?)",[(x,) for x in self.alerts])
        self.events.clear()
        self.alerts.clear()

    def emit(self,p,t,k,msg=""):
        self.events.append((self.j.day,p["name"],p["model"],t.isoformat(),k,json.dumps(p)))
        if msg and p["model"]=="M11":
            self.alerts.append(msg if k=="SETUP" else f"PAPER • {p['symbol']} | {t:%H:%M:%S} IST\n{msg}")

    def reset(self):
        self.spot.clear()
        self.quote.clear()
        self.end.clear()

    def cancel(self,key,t,reason):
        p=self.books.pop(key)
        self.previous[key]=t
        self.emit(p,t,"CANCEL","Cancelled • "+reason if p.get("oh") else "")

    def clock(self,t):
        for key,p in list(self.books.items()):
            if p.get("entry") or "oh" in p:
                q=self.quote.get(p["token"])
                since=q[0] if q else stamp(p.get("at",p["mark"]))+ (timedelta(0) if "at" in p else STEP)
                if (t-since).total_seconds()>30 and not p.get("stale"):
                    p["stale"]=True
                    self.emit(p,t,"GAP","Option feed delayed • check position")
                elif q and (t-since).total_seconds()<=3 and p.pop("stale",False):
                    self.emit(p,t,"RESTORED","Option feed restored")
            if not p.get("entry"):
                if t.hour>=15:
                    self.cancel(key,t,"15:00 cutoff")
                elif not p.get("oh") and not p.get("warned") and (t-stamp(p["mark"])-STEP).total_seconds()>30:
                    p["warned"]=True
                    self.emit(p,t,"GAP","Option candle delayed • entry suspended")
            elif t.strftime("%H:%M")>="15:25":
                p.setdefault("pending","EOD")
                self.manage(key,p,t)

    def bar(self,n,t,b,now):
        if self.end.get(n,t)>t:
            return
        # A skipped candle could have cancelled an old setup.
        if n in self.validated and self.validated[n]<t:
            self.retries={k:v for k,v in self.retries.items() if not k.startswith(n+"-")}
            for k,p in list(self.books.items()):
                if p["name"]==n and "entry" in p: p["reversed"]=True
                if p["name"]==n and "entry" not in p:
                    self.cancel(k,now,"Missing 5m history")
        self.validated[n]=self.end[n]=t+STEP
        d=int(b["direction"])
        h,l,c,st=map(float,(b["high"],b["low"],b["close"],b["st"]))
        gap=d*((l if d==1 else h)-st)
        reject=(c-st)*d>0
        exact=gap<=0 and reject
        dynamic=min(st*.0001,float(b["atr"])*.1)
        locked=None
        for model in ("M11","M10D","M1","M2","M3","M9","M10A","spot","option","latched","premium_stop"):
            key=n+"-"+model
            old=self.books.get(key)
            rolling=model in ("M10D","M10A")
            watch=rolling or model in ("M9","M11")
            limit=dynamic if watch else {"M2":st*.00005,"M3":st*.0001}.get(model,0)
            near=reject and 0<gap<=limit
            retry=self.retries.get(key)
            if retry and (retry["d"]!=d or now.hour>=15):
                self.retries.pop(key)
                retry=None
            reentry=False
            replaced=None
            if old:
                if old.get("entry"):
                    if d!=old["d"]: old["reversed"]=True
                    continue
                if t<=stamp(old["mark"]) or now.hour>=15:
                    continue
                if old["d"]!=d:
                    if old.get("reentry") or (c-old["opposite"])*old["d"]<0:
                        self.cancel(key,now,"5m invalidation")
                    continue
                if not watch or old["gap"]<=0:
                    continue
                closer=model in ("M11","M10D") and near and gap<old["gap"]-1e-9
                if exact or closer:
                    replaced=old["mark"]
                    self.emit(old,now,"REPLACED")
                    del self.books[key]
                else:
                    if rolling and near:
                        old["observe"]=True
                        old["ready"]=(t+2*STEP).isoformat()
                        self.emit(old,now,"EXTEND",f"Still near ST • observe until {t+2*STEP:%H:%M} IST" if "oh" in old else "")
                    elif old["observe"] and (not rolling or reject and gap>limit):
                        old["observe"]=False
                        old["ready"]=(t+STEP).isoformat()
                        self.emit(old,now,"READY")
                    continue
            else:
                if now.hour>=15 or not (near or exact): continue
                if retry and exact:
                    reentry=True
                elif t<self.previous.get(key,t):
                    continue
                self.retries.pop(key,None)
            side="CE" if d==1 else "PE"
            try:
                if locked is None:
                    locked=contract(self.j.engines[n].master,n,side,l if d==1 else h,self.j.day)
                opt=locked
            except (ValueError,KeyError):
                if model=="M11": self.alerts.append(f"PAPER • {n} | Setup unavailable • no eligible contract")
                continue
            observe=near and watch and model!="M11"
            p=dict(**opt,name=n,model=model,mark=t.isoformat(),d=d,hi=h,lo=l,st=st,
                   gap=gap,limit=limit,observe=observe,replaced=replaced,reentry=reentry,
                   ready=(t+(2 if observe else 1)*STEP).isoformat(),
                   idea=retry["idea"] if reentry else n+"-"+t.isoformat(),
                   prior_net=retry["net"] if reentry else 0,
                   level=h if d==1 else l,opposite=l if d==1 else h)
            self.books[key]=p
            self.emit(p,now,"MARK")
            if model.startswith("M"):
                tokens={opt["token"]}
                for s in ("CE","PE"):
                    ks,m=self.j.rec.pool.get((n,s),([],{}))
                    if ks:
                        i=min(range(len(ks)),key=lambda i:abs(ks[i]-opt["strike"]))
                        tokens.update(m[k] for k in ks[max(0,i-2):i+3])
                self.j.rec.extra.update(tokens)
                self.db.executemany("insert or ignore into archive_list values(?,?)",[(self.j.day,k) for k in tokens])

    def history(self,token,rows,now):
        for p in self.books.values():
            if token!=p["token"] or "oh" in p or now.hour>=15:
                continue
            for r in rows:
                if stamp(r["date"])!=stamp(p["mark"]): continue
                hi,lo,tick=map(paisa,(r["high"],r["low"],p["tick"]))
                sl=lo*99//(100*tick)*tick
                if sl<=0 or hi<lo or hi%tick or lo%tick: continue
                p.update(oh=hi,ol=lo,stop=sl)
                self.emit(p,now,"SETUP",setup(p))
                break
        if token in self.quote:
            self.evaluate(None,token,{},now)

    def tick(self,x,t,now,spots):
        tok=x["instrument_token"]
        n=spots.get(tok)
        if n:
            if n in self.spot and t<self.spot[n][0]: return
            if x["last_price"]<=0: return
            self.spot[n]=(t,x["last_price"])
        else:
            if tok in self.quote and t<self.quote[tok][0]: return
            def top(side):
                row=((x.get("depth") or {}).get(side) or [{}])[0]
                return (paisa(row["price"]),row["quantity"]) if row.get("quantity",0)>0 and row.get("price",0)>0 else (0,0)
            bid,bq=top("buy")
            ask,aq=top("sell")
            last=x.get("last_trade_time")
            valid=last is not None and 0<=(now-last.astimezone(now.tzinfo)).total_seconds()<=3
            self.quote[tok]=(t,bid,bq,ask,aq,paisa(x["last_price"]) if valid and x.get("last_price",0)>0 else 0,last.astimezone(now.tzinfo) if valid else None)
        self.evaluate(n,tok,x,now)

    def evaluate(self,n,tok,x,now):
        for key,p in list(self.books.items()):
            if n!=p["name"] and tok!=p["token"]: continue
            if p.get("entry"):
                if n and p["model"]!="premium_stop" and (x["last_price"]-p["opposite"])*p["d"]<=0:
                    p["reversed"]=True
                    p.setdefault("pending","Spot SL")
                if now.strftime("%H:%M")>="15:25": p.setdefault("pending","EOD")
                if x: self.manage(key,p,now)
                continue
            if "oh" not in p or p["observe"] or now.hour>=15: continue
            end=self.end.get(p["name"])
            if not end or not end<=now<end+STEP: continue
            spot=self.spot.get(p["name"])
            q=self.quote.get(p["token"])
            if not spot or not q: continue
            qt,bid,bq,ask,aq,ltp,last=q
            if min(qt,spot[0])<stamp(p["ready"]) or (now-min(qt,spot[0])).total_seconds()>3: continue
            a=(spot[1]-p["level"])*p["d"]>0
            b=ltp>p["oh"] and last>=stamp(p["ready"]) and (now-last).total_seconds()<=3
            p["seen_spot"]=a or p.get("seen_spot",False)
            p["seen_option"]=b or p.get("seen_option",False)
            ok={"spot":a,"option":b,"latched":p["seen_spot"] and p["seen_option"]}.get(p["model"],a and b)
            if not ok or ask%paisa(p["tick"]) or bid%paisa(p["tick"]) or not 0<bid<=ask or aq<3*p["size"] or ask<=p["stop"]: continue
            if p["model"] not in ("spot","latched") and ask<=p["oh"]: continue
            p.update(entry=ask,at=now.isoformat(),spot=spot[1],ltp=ltp,spot_time=spot[0].isoformat(),
                     quote_time=qt.isoformat(),ask_qty=aq,r=ask-p["stop"],trail=p["stop"],left=3,
                     stage=0,peak=0,sales=[])
            targets=" | ".join(f"{i}R {cash(ask+i*p['r'])}" for i in range(1,5))
            action="RE-ENTRY" if p["reentry"] else "BUY"
            self.emit(p,now,"BUY",f"{action} 3 × {p['size']} @ {cash(ask)}\nSpot {spot[1]:,.2f} | LTP {cash(ltp)}\n"
                      f"{stops(p)}\nRisk {risk(p,ask)}\n{targets}")

    def manage(self,key,p,now):
        q=self.quote.get(p["token"])
        if not q or (now-q[0]).total_seconds()>3 or not q[1] or q[1]%paisa(p["tick"]) or (q[3] and q[1]>q[3]):
            if p.get("pending") and not p.get("warn_exit"):
                p["warn_exit"]=True
                self.emit(p,now,"WAIT","Exit pending • waiting for bid")
            return
        _,bid,bq,*_=q
        r=p["r"]
        gain=bid-p["entry"]
        p["peak"]=max(p["peak"],gain/r)
        if bid<=p["trail"]:
            p.setdefault("pending","Premium SL" if not p["stage"] else "Cost" if p["stage"]==1 else "Trail")
        stage=max(p["stage"],gain//r)
        count=p["left"] if p.get("pending") else min(2,stage)-min(2,p["stage"])
        if count and bq<count*p["size"]:
            if not p.get("depth_warning"):
                p["depth_warning"]=True
                self.emit(p,now,"WAIT","Insufficient bid quantity • fill pending")
            return
        if not count and stage==p["stage"]: return
        if count:
            p["sales"].append(dict(price=bid,lots=count,time=now.isoformat(),reason=p.get("pending","Target")))
            p["left"]-=count
        if p["left"]:
            p.update(stage=stage,trail=p["entry"]+(stage-1)*r)
            booked=sum((s["price"]-p["entry"])*s["lots"]*p["size"] for s in p["sales"])
            action=f"Sold {count} @ {cash(bid)} | " if count else ""
            self.emit(p,now,"TRAIL",f"{stage}R • {action}{p['left']} left\nBooked {cash(booked)} gross | SL {cash(p['trail'])}\nNext {cash(p['entry']+(stage+1)*r)}")
        else:
            p.update(totals(p))
            p["idea_net"]=round(p["net"]+p["prior_net"],2)
            if (p["model"] in ("M11","M10D","M9","M10A") and p["gap"]>0
                    and p["pending"]=="Premium SL" and not p["stage"]
                    and not p.get("reversed") and now.hour<15):
                spot=self.spot.get(p["name"])
                if spot and 0<=(now-spot[0]).total_seconds()<=3 and (spot[1]-p["opposite"])*p["d"]>0:
                    self.retries[key]=dict(idea=p["idea"],d=p["d"],net=p["net"])
                    self.emit(p,now,"RETRY_ELIGIBLE")
            legs=" | ".join(f"{x['lots']}×{cash(x['price'])}" for x in p["sales"])
            mins=int((now-stamp(p["at"])).total_seconds()//60)
            self.emit(p,now,"CLOSE",f"{p['pending']} • {mins} min • Peak {p['peak']:.2f}R\n{legs}\n"
                      f"Gross ₹{p['gross']:,.2f} | Fees ₹{p['fees']:,.2f} | Slip ₹{p['slip']}\nEst. net ₹{p['net']:+,.2f}")
            self.previous[key]=now
            del self.books[key]

    def summary(self,start=None,label="Daily",end=None):
        end=end or self.j.day
        rows=[json.loads(r[0]) for r in self.db.execute(
            "select payload from paper_events where day between ? and ? and model='M11' and kind='CLOSE'",
            (start or end,end))]
        lines=[f"PAPER • {label} | {end} IST"]
        for n in NAMES:
            group=[p for p in rows if p["name"]==n]
            lines.append(f"{n} {sum(p['net']>0 for p in group)}/{len(group)} wins | ₹{sum(p['net'] for p in group):+,.2f}")
            if not start:
                lines.extend(f"{p['at'][11:16]} {p['symbol']} ₹{p['net']:+,.2f}" for p in group)
        lines.append("Hits  "+"  ".join(f"{i}R {sum(p['stage']>=i for p in rows)}" for i in range(1,6)))
        for k,title in (("gross","Gross"),("fees","Brokerage + taxes"),("slip","Slippage"),("net","Est. net")):
            lines.append(f"{title} ₹{sum(p[k] for p in rows):,.2f}")
        unresolved=[p["symbol"] for p in self.books.values() if p["model"]=="M11" and "entry" in p]
        if unresolved and self.j.day==end: lines.append("Excluded open: "+", ".join(unresolved))
        return "\n".join(lines)

    def finish(self):
        day=date.fromisoformat(self.j.day)
        nextday=day+timedelta(days=3 if day.weekday()==4 else 1)
        self.j.announce("summary",self.summary())
        if day.weekday()==4:
            self.j.announce("week",self.summary(str(day-timedelta(days=day.weekday())),"Weekly"))
        if day.month!=nextday.month:
            self.j.announce("month",self.summary(str(day.replace(day=1)),"Monthly"))
