"""V3.0 paper-only state machine. Exchange-local IST timestamps, prices in rupees.
Position premiums and thresholds are integer paise. No broker dependency."""
from datetime import datetime, timedelta
from decimal import Decimal
from .runtime import IST, CUTOFF, SQUARE
import math
from copy import deepcopy


STEP = timedelta(minutes=5)
NAMES = ("NIFTY", "BANKNIFTY", "SENSEX")
POLICIES = ("DUAL", "PREMIUM", "SPOT")


def stamp(t):
    if isinstance(t, str):
        t = datetime.fromisoformat(t)
    return t.astimezone(IST) if t.tzinfo else t.replace(tzinfo=IST)


def paisa(price):
    v = Decimal(str(price)) * 100
    if not v.is_finite() or v <= 0 or v != int(v):
        raise ValueError("Invalid price")
    return int(v)


def fees(name, buy, sell, qty):
    # Approximate INR per round trip, one executed order each way.
    turnover = (buy+sell)*qty/100
    exchange = .000325 if name=="SENSEX" else .0003553
    return round((40+turnover*(exchange+.000001))*1.18
                 +sell*qty/100*.0015+buy*qty/100*.00003,2)


def levels(low, ask, tick):
    low, ask, tick = map(paisa, (low, ask, tick))
    if low % tick or ask % tick:
        raise ValueError("Off tick")
    stop = low * 99 // (100 * tick) * tick
    if not 0 < stop < ask:
        raise ValueError("Invalid risk")
    return stop, ask-stop


def contract(master, name, side, spot, day):
    exchange = "BFO" if name == "SENSEX" else "NFO"
    valid = [r for r in master if r.get("name") == name and r.get("exchange") == exchange
             and r.get("instrument_type") == side and str(r.get("expiry") or "") >= str(day)
             and float(r.get("strike") or 0) > 0]
    expiry = min(str(r["expiry"]) for r in valid)
    datetime.strptime(expiry, "%Y-%m-%d")
    pool = [r for r in valid if str(r["expiry"]) == expiry]
    strike = min((float(r["strike"]) for r in pool), key=lambda k: (abs(k-spot), -k))
    r, = [r for r in pool if float(r["strike"]) == strike]
    if min(int(r["instrument_token"]), int(r["lot_size"]), paisa(r["tick_size"])) <= 0:
        raise ValueError("Invalid contract")
    return dict(token=int(r["instrument_token"]), symbol=r["tradingsymbol"], expiry=expiry,
                size=int(r["lot_size"]), tick=float(r["tick_size"]), strike=strike)


def plans(name):
    return ["PT7"] if name == "SENSEX" else ["PT1","PT2","PT3","PT4","PT5","PT6"]


class Engine:
    def __init__(self, name, day, master, emit, state=None):
        if name not in NAMES:
            raise ValueError("Unknown index")
        self.name, self.master, self.emit = name, master, emit
        self.day = str(day)
        self.s = state or dict(day=self.day, name=name, bar=None, spot=None, setup={}, active={},
                               blocked={}, records={}, lows={}, counter=0, ended=False)
        if self.s["day"] != self.day or self.s["name"] != name:
            raise ValueError("Wrong journal")

    def note(self, pt, t, kind, **data):
        self.emit(dict(time=t.isoformat(), index=self.name, portfolio=pt, kind=kind, **data))

    def clock(self, t):
        if t.tzinfo is None or t.utcoffset()!=timedelta(hours=5,minutes=30):
            raise ValueError("IST required at engine boundary")
        if str(t.date()) != self.day:
            raise ValueError("Wrong session")
        for pt,b in list(self.s["setup"].items()):
            if t.time()>=CUTOFF or (b.get("trigger") and (t-stamp(b["trigger"])).total_seconds()>5):
                self.cancel(pt,t,"CUTOFF" if t.time()>=CUTOFF else "ENTRY_TIMEOUT")
        if t.time() >= SQUARE:
            for p in self.s["records"].values():
                self.request(p,t,"EOD")
            self.s["ended"] = True

    def cancel(self,pt,t,reason):
        previous=self.s["setup"].pop(pt,None)
        self.s["blocked"][pt]=t.isoformat()
        self.note(pt,t,"CANCEL",reason=reason,setup=deepcopy(previous),spot_snapshot=deepcopy(self.s["spot"]),indicators=deepcopy(self.s["bar"]))

    def request(self,p,t,reason,only=None):
        for mode,leg in p["legs"].items():
            if (only is None or mode in only) and not leg.get("exit") and not leg.get("pending"):
                leg.update(pending=reason,requested=t.isoformat())
                self.note(p["pt"],t,"EXIT_PENDING",trade=p["id"],policy=mode,reason=reason)

    def bar(self,t,b):
        # t is the OPEN of a completed five-minute candle.
        end=t+STEP
        if t.minute%5 or t.second or t.microsecond or str(t.date())!=self.day:
            raise ValueError("Unaligned bar")
        if self.s["bar"] and stamp(self.s["bar"]["end"])>=end:
            return
        self.clock(end)
        o,h,l,c,st,atr=[float(b[k]) for k in ("open","high","low","close","st","atr")]
        d=int(b["direction"])
        if not (all(math.isfinite(x) for x in (o,h,l,c,st,atr)) and 0<l<=min(o,c)<=max(o,c)<=h and atr>0 and d in (-1,1)):
            raise ValueError("Invalid bar")
        self.s["bar"]=dict(end=end.isoformat(),atr=atr,twap=b.get("twap"),rsi=b.get("rsi"))
        for p in self.s["records"].values():
            if p["pt"]!="PT3" and p["trail"] and stamp(p["trail"])<end and d!=p["d"]:
                self.request(p,end,"SPOT_ST")
        if end.time()>=CUTOFF:
            return
        for pt in plans(self.name):
            if pt in self.s["active"] or (pt in self.s["blocked"] and t<=stamp(self.s["blocked"][pt])):
                continue
            old=self.s["setup"].get(pt)
            if old:
                if old.get("trigger"):
                    continue
                if old["d"]*(c-old["sl"])<0 and d!=old["d"]:
                    self.cancel(pt,end,"OPTION_C")
                    self.s["blocked"][pt]=t.isoformat()
                continue
            tol=0 if pt=="PT7" else .0001 if pt=="PT5" else .0002
            if (c-st)*d<=0 or h==l or (l>st*(1+tol) if d==1 else h<st*(1-tol)):
                continue
            self.s["setup"][pt]=dict(mark=t.isoformat(),d=d,level=h if d==1 else l,
                                      sl=l if d==1 else h,body=abs(c-o)/(h-l))
            self.note(pt,end,"SETUP",**self.s["setup"][pt])

    def spot(self,t,price):
        if not math.isfinite(price) or price<=0:
            return
        if self.s["spot"] and stamp(self.s["spot"]["time"])>t:
            return
        self.clock(t)
        self.s["spot"]=dict(time=t.isoformat(),price=price)
        for p in self.s["records"].values():
            delta=p["d"]*(price-p["spot"])
            p["spot_best"]=max(p["spot_best"],delta)
            p["spot_worst"]=min(p["spot_worst"],delta)
            if p["d"]*(price-p["spot_sl"])<=0:
                p.setdefault("spot_breach",t.isoformat())
                self.request(p,t,"SPOT_SL",{"SPOT","DUAL"})
        q=self.s["bar"]
        for pt,b in list(self.s["setup"].items()):
            d=b["d"]
            if d*(price-b["sl"])<=0:
                if b.get("trigger"):
                    self.cancel(pt,t,"INVALID_BEFORE_FILL")
                continue
            if b.get("trigger") or d*(price-b["level"])<=0:
                continue
            if not q or not stamp(q["end"])<=t<stamp(q["end"])+STEP:
                self.cancel(pt,t,"STALE_INDICATORS")
                continue
            ratio=abs(price-b["sl"])/q["atr"]
            if (b["body"]+1e-10<.5 or ratio>=2 or
                (pt=="PT5" and (not q["twap"] or d*(price-q["twap"])<=0)) or
                (pt=="PT6" and (q["rsi"] is None or not 45<=q["rsi"]<55))):
                self.cancel(pt,t,"FILTER")
                continue
            try:
                opt=contract(self.master,self.name,"CE" if d==1 else "PE",price,t.date())
            except (KeyError,ValueError,TypeError):
                self.cancel(pt,t,"NO_CONTRACT")
                continue
            score=sum((t.hour<12,t<stamp(b["mark"])+2*STEP,ratio<1))
            b.update(trigger=t.isoformat(),opt=opt,score=score,spot=price,ratio=ratio,indicators=q)
            self.note(pt,t,"BREAKOUT",**b)

    def option_bar(self,token,t,b,received):
        if t+STEP>received or t.date()!=received.date() or t.minute%5 or t.second or t.microsecond:
            return
        if not any(z.get("opt",{}).get("token")==token and z["mark"]==t.isoformat()
                   for z in self.s["setup"].values()) and not any(p["token"]==token for p in self.s["records"].values()):
            return
        try:
            o,h,l,c=[paisa(b[k]) for k in ("open","high","low","close")]
            if not (l<=min(o,c)<=max(o,c)<=h and h>l and float(b["volume"])>0):
                return
        except (ValueError,KeyError,TypeError,ArithmeticError):
            return
        self.s["lows"][str(token)+"|"+t.isoformat()]=l
        for p in self.s["records"].values():
            if (p["pt"]=="PT3" and p["token"]==token and p["trail"] and
                stamp(p["trail"])<t+STEP and b.get("direction")==-1):
                self.request(p,received,"OPTION_ST")

    def enter(self,pt,b,t,ask,bid,low):
        opt=b["opt"]
        try:
            sl,risk=levels(low/100,ask/100,opt["tick"])
            if bid<=sl:
                raise ValueError()
        except ValueError:
            self.cancel(pt,t,"INVALID_PREMIUM_RISK")
            return
        trend=b["score"]>=2
        lots=3 if pt=="PT6" else (5 if pt=="PT4" else 3) if trend and pt in ("PT2","PT3","PT4","PT7") else 1
        target=2 if pt=="PT6" else 1 if pt=="PT5" or (pt in ("PT2","PT3","PT7") and not trend) else None
        self.s["counter"]+=1
        uid=f'{self.name}-{self.day}-{pt}-{self.s["counter"]}'
        p=dict(**opt,id=uid,pt=pt,d=b["d"],score=b["score"],entry=t.isoformat(),mark=b["mark"],
               spot=b["spot"],spot_sl=b["sl"],spot_best=0,spot_worst=0,ask=ask,sl=sl,risk=risk,
               low=low,entry_spot=self.s["spot"]["price"],lots=lots,qty=lots*opt["size"],target=target,trail=None,stage=0,
               min_bid=bid,max_bid=bid,legs={k:{} for k in POLICIES},milestones={})
        self.s["records"][uid]=p
        self.s["active"][pt]=uid
        del self.s["setup"][pt]
        self.note(pt,t,"ENTRY",trade=uid,position=deepcopy(p))

    def quote(self,token,t,bid,ask=None,now=None):
        now=now or t
        self.clock(now)
        if not 0<=(now-t).total_seconds()<=3 or t.date()!=now.date():
            return
        try:
            bid=paisa(bid)
        except (ValueError,ArithmeticError):
            return
        for p in list(self.s["records"].values()):
            if p["token"]!=token or bid%paisa(p["tick"]) or stamp(p.get("last",p["entry"]))>t:
                continue
            self.mark(p,t,bid)
        try:
            ask=paisa(ask)
        except (ValueError,ArithmeticError):
            return
        if ask<bid:
            return
        for pt,b in list(self.s["setup"].items()):
            if b.get("opt",{}).get("token")!=token or stamp(b["trigger"])>t:
                continue
            tick=paisa(b["opt"]["tick"])
            spot=self.s["spot"]
            if bid%tick or ask%tick or not 0<=(now-stamp(spot["time"])).total_seconds()<=3:
                continue
            low=self.s["lows"].get(str(token)+"|"+b["mark"])
            if low and b["d"]*(spot["price"]-b["level"])>0:
                self.enter(pt,b,t,ask,bid,low)

    def mark(self,p,t,bid):
        p["last"]=t.isoformat()
        for leg in p["legs"].values():
            if leg.get("exit"):
                leg["post_high"]=max(leg.get("post_high",bid),bid)
                leg["post_low"]=min(leg.get("post_low",bid),bid)
        p["min_bid"]=min(p["min_bid"],bid)
        p["max_bid"]=max(p["max_bid"],bid)
        stage=(bid-p["ask"])//p["risk"]
        pt=p["pt"]
        for mode,leg in p["legs"].items():
            if leg.get("exit"):
                continue
            if leg.get("pending") and t<stamp(leg["requested"]):
                continue
            reason=leg.get("pending")
            if not reason:
                leg["best_bid"]=max(leg.get("best_bid",bid),bid)
                leg["max_R"]=max(leg.get("max_R",0),stage)
                if p["trail"] and bid<=p["ask"]:
                    reason="COST_SL"
                elif mode!="SPOT" and bid<=p["sl"]:
                    reason="PREMIUM_SL"
                elif p["target"] and stage>=p["target"]:
                    reason="TARGET"
            if reason:
                leg.update(exit=t.isoformat(),price=bid,reason=reason,gross=(bid-p["ask"])*p["qty"]/100)
                leg["fees"]=fees(self.name,p["ask"],bid,p["qty"])
                leg["net"]=round(leg["gross"]-leg["fees"],2)
                if mode=="DUAL":
                    del self.s["active"][pt]
                    self.s["blocked"][pt]=t.isoformat()
                self.note(pt,t,"EXIT",trade=p["id"],policy=mode,symbol=p["symbol"],bid=bid,
                          ask=p["ask"],reason=reason,gross=leg["gross"],net=leg["net"],fees=leg["fees"],R=(bid-p["ask"])/p["risk"])
        if not p["legs"]["DUAL"].get("exit") and stage>p["stage"] and not p["legs"]["DUAL"].get("pending"):
            self.note(pt,t,"MILESTONE",trade=p["id"],symbol=p["symbol"],stage=stage,
                      bid=bid,ask=p["ask"],gross=(bid-p["ask"])*p["qty"]/100)
        if stage>p["stage"]:
            for k in range(p["stage"]+1,min(stage,5)+1):
                p["milestones"][str(k)]=t.isoformat()
            p["stage"]=stage
        if not p["target"] and stage>=2 and not p["trail"]:
            p["trail"]=t.isoformat()
            if not p["legs"]["DUAL"].get("exit"):
                self.note(pt,t,"STOP_TO_ENTRY",trade=p["id"],price=p["ask"])
        if all(z.get("exit") for z in p["legs"].values()) and not p.get("complete"):
            p["complete"]=True
        if self.s["ended"] and t.time()>=SQUARE and all(z.get("exit") for z in p["legs"].values()):
            self.note(pt,t,"FOLLOWUP",trade=p["id"],position=p)
            del self.s["records"][p["id"]]
