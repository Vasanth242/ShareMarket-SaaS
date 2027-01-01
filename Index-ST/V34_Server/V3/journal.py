"""Single-writer V3 paper journal. No messaging credentials in the database."""
import os
import json
import sqlite3
from .engine import Engine, NAMES, stamp


def money(p):
    return f"₹{p/100:,.2f}"


def message(e):
    if e["portfolio"] not in (("PT2","PT3") if os.getenv("V31_PT3")=="1" else ("PT2",)) or e.get("policy","DUAL")!="DUAL":
        return None
    k=e["kind"]
    top=f"PAPER • {e['portfolio']} • {e['index']} • {k}\n{e['time'][0:10]} {e['time'][11:19]} IST"
    if "trade" in e:
        top+="\n"+e["trade"]
    if k=="ENTRY":
        p=e["position"]
        targets="  ".join(f"{i}R {money(p['ask']+p['risk']*i)}" for i in range(1,6))
        return (f"{top}\n{p['symbol']} • {p['expiry']} • Score {p['score']}/3"
                f"\n{p['lots']} lot(s) × {p['size']} • Ask {money(p['ask'])}"
                f"\nTouch low {money(p['low'])} • Premium SL {money(p['sl'])}"
                f"\n1R {money(p['risk'])} • Planned gross risk {money(p['qty']*p['risk'])}"
                f"\n{targets}\nSpot {p['spot']:.2f} • Spot SL {p['spot_sl']:.2f}"
                "\nFirst stop wins • "+("Book at 1R" if p["target"] else "At 2R move premium SL to entry and follow "+("option ST" if p["pt"]=="PT3" else "spot ST")))
    if k=="SETUP":
        return f"{top}\n{'CE above' if e['d']==1 else 'PE below'} {e['level']:.2f} • Spot SL {e['sl']:.2f}\nWaiting for breakout and entry checks."
    if k=="MILESTONE":
        return f"{top}\n{e['symbol']} • {e['stage']}R • Bid {money(e['bid'])}\nGross open P&L ₹{e['gross']:,.2f}"
    if k=="STOP_TO_ENTRY":
        return top+"\nPremium stop moved to "+money(e["price"])+". Fees and slippage still apply."
    if k=="EXIT":
        return (f"{top}\n{e['symbol']} • {e['reason']} • {e['R']:+.2f}R"
                f"\nBuy {money(e['ask'])} • Sell {money(e['bid'])}"
                f"\nGross ₹{e['gross']:,.2f} • Est. fees ₹{e['fees']:,.2f}\nEst. net ₹{e['net']:,.2f}")
    if k in ("CANCEL","EXIT_PENDING","DATA_GAP"):
        return top+"\n"+e["reason"]+(" • Waiting for fresh bid" if k=="EXIT_PENDING" else "")
    return None


class Journal:
    def __init__(self,path,day,master):
        self.db=sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS announcements(id TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS snapshots(name TEXT PRIMARY KEY, payload TEXT);
        CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, payload TEXT);
        CREATE TABLE IF NOT EXISTS outbox(seq INTEGER PRIMARY KEY, body TEXT, sent INTEGER DEFAULT 0);
        """)
        self.engines={}
        self.pending=[]
        for name in NAMES:
            row=self.db.execute("SELECT payload FROM snapshots WHERE name=?",(name,)).fetchone()
            state=json.loads(row[0]) if row else None
            if state and state["day"]!=str(day):
                if any(not p.get("complete") for p in state["records"].values()):
                    raise RuntimeError("Unresolved earlier paper session. Reconcile before continuing.")
                state=None
            self.engines[name]=Engine(name,day,master,self.pending.append,state)
        self.day=str(day)

    def save(self):
        with self.db:
            if hasattr(self,"rec"): self.rec.flush()
            if hasattr(self,"desk"): self.desk.save()
            for name,e in self.engines.items():
                self.db.execute("INSERT OR REPLACE INTO snapshots VALUES (?,?)",
                                (name,json.dumps(e.s,allow_nan=False)))
            for event in self.pending:
                self.db.execute("INSERT INTO events(payload) VALUES (?)",(json.dumps(event,allow_nan=False),))
                body=None if hasattr(self,"desk") else message(event)
                if body:
                    self.db.execute("INSERT INTO outbox(body) VALUES (?)",(body,))
        self.pending.clear()

    def announce(self,key,text):
        with self.db:
            row=self.db.execute("INSERT OR IGNORE INTO announcements VALUES (?)",(self.day+"-"+key,))
            if row.rowcount:
                self.db.execute("INSERT INTO outbox(body) VALUES (?)",(text,))

    def summary(self):
        if hasattr(self,"desk"): return self.desk.summary()
        records=[json.loads(r[0]) for r in self.db.execute(
            "SELECT payload FROM events WHERE json_extract(payload,'$.kind')='EXIT' AND substr(json_extract(payload,'$.time'),1,10)=?",(self.day,))]
        lines=["PAPER • "+self.day+" • Estimated net by portfolio"]
        for n in range(1,8):
            pt="PT"+str(n)
            vals=[r["net"] for r in records if r["portfolio"]==pt and r["policy"]=="DUAL"]
            lines.append(f"{pt} • {len(vals)} exits • ₹{sum(vals):,.2f}")
        unresolved=sum(not p.get("complete") for e in self.engines.values() for p in e.s["records"].values())
        lines.append(f"Unresolved comparison groups {unresolved}. Portfolios overlap.")
        return "\n".join(lines)
