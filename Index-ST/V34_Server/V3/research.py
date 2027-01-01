"""Passive feed archive. Prices in rupees. Events retain V3 paise units."""
from .engine import stamp, STEP, NAMES
import json
from bisect import bisect_left

class Recorder:
    def __init__(self,j,spots,master):
        self.j=j
        self.spots=spots
        self.extra=set()
        self.pool={}
        self.buf=[]
        self.trade_times=[]
        self.seen=set()
        db=j.db
        db.executescript("""
        CREATE TABLE IF NOT EXISTS trade_times(seq INTEGER PRIMARY KEY,last_trade TEXT);
        CREATE TABLE IF NOT EXISTS ticks(seq INTEGER PRIMARY KEY,day TEXT,t TEXT,processed TEXT,token INTEGER,name TEXT,ltp REAL,bid REAL,ask REAL,bq INTEGER,aq INTEGER,oi INTEGER,volume INTEGER);
        CREATE INDEX IF NOT EXISTS tickday ON ticks(day,token,seq);
        CREATE TABLE IF NOT EXISTS universe(day,token,name,symbol,expiry,strike,side,size,tick,PRIMARY KEY(day,token));
        CREATE TABLE IF NOT EXISTS history5(day,token,t,o,h,l,c,v,PRIMARY KEY(day,token,t));
        CREATE TABLE IF NOT EXISTS signals(day,name,t,processed,fields);
        CREATE TABLE IF NOT EXISTS option_st(day,token,t,direction);
        CREATE TABLE IF NOT EXISTS health(day,t,token,status);
        """)
        self.seq=db.execute("select coalesce(max(seq),0) from ticks").fetchone()[0]
        groups={}
        with db:
            for tok,name in spots.items():
                db.execute("replace into universe values(?,?,?,?,?,?,?,?,?)",(j.day,tok,name,name,None,None,'SPOT',None,None))
            for r in master:
                n=r.get('name')
                side=r.get('instrument_type')
                exp=str(r.get('expiry') or '')
                if n not in NAMES or side not in ('CE','PE') or exp<j.day or r.get('exchange')!=('BFO' if n=='SENSEX' else 'NFO'): continue
                k=float(r['strike'])
                tok=int(r['instrument_token'])
                groups.setdefault((n,side),{}).setdefault(exp,{})[k]=tok
                db.execute("replace into universe values(?,?,?,?,?,?,?,?,?)",(j.day,tok,n,r['tradingsymbol'],exp,k,side,r['lot_size'],r['tick_size']))
        for key,g in groups.items():
            m=g[min(g)]
            self.pool[key]=(sorted(m),m)
        j.rec=self
        for e in j.engines.values(): e.emit=self.event

    def event(self,e):
        e['feed_seq']=self.seq
        self.j.pending.append(e)

    def log(self,t,status,tok=None):
        self.j.db.execute('insert into health values(?,?,?,?)',(self.j.day,t.isoformat(),tok,status))

    def tick(self,x,t,now):
        tok=x['instrument_token']
        n=self.spots.get(tok)
        ltp=x.get('last_price')
        if n and ltp and ltp>0 and len(self.extra)<240:
            for side in ('CE','PE'):
                if (n,side) not in self.pool: continue
                ks,m=self.pool[n,side]
                i=bisect_left(ks,ltp)
                if i==len(ks) or (i and ltp-ks[i-1]<ks[i]-ltp): i-=1
                self.extra.update(m[k] for k in ks[max(0,i-1):i+2])
        def top(side):
            a=(x.get('depth') or {}).get(side) or [{}]
            q=a[0].get('quantity') or 0
            return (a[0].get('price') if q>0 else None,q)
        b,bq=top('buy')
        a,aq=top('sell')
        self.seq+=1
        if x.get("last_trade_time"):
            self.trade_times.append((self.seq,x["last_trade_time"].astimezone(t.tzinfo).isoformat()))
        self.buf.append((self.seq,self.j.day,t.isoformat(),now.isoformat(),tok,n,ltp,b,a,bq,aq,x.get('oi'),x.get('volume_traded')))

    def flush(self):
        self.j.db.executemany('insert into ticks values(?,?,?,?,?,?,?,?,?,?,?,?,?)',self.buf)
        self.j.db.executemany('insert into trade_times values(?,?)',self.trade_times)
        self.trade_times.clear()
        self.buf.clear()

    def history(self,tok,end,rows,now,b=None):
        db=self.j.db
        db.executemany('insert or ignore into history5 values(?,?,?,?,?,?,?,?)',
            ((self.j.day,tok,t.isoformat(),r['open'],r['high'],r['low'],r['close'],r.get('volume'))
             for r in rows for t in [stamp(r['date'])] if t+STEP<=end and (tok not in self.seen or t.date()==end.date())))
        self.seen.add(tok)
        if b:
            db.execute('insert into signals values(?,?,?,?,?)',(self.j.day,self.spots[tok],(end-STEP).isoformat(),now.isoformat(),json.dumps(b,default=str)))
