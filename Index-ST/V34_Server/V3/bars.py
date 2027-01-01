"""Completed candle calculations used by both replay and the paper adapter."""
import pandas as pd
from .engine import STEP, stamp
from .indicators import add_supertrend


def completed(rows,end):
    bars=[dict(b,date=stamp(b["date"])) for b in rows if stamp(b["date"])+STEP<=end]
    if len(bars)<16 or bars[-1]["date"]+STEP!=end or not all(a["date"]<b["date"] for a,b in zip(bars,bars[1:])):
        raise ValueError("Incomplete history")
    f=add_supertrend(pd.DataFrame(bars),10,3)
    c=f.close
    def w(s,n=14):
        s=s.copy()
        s.iloc[n]=s.iloc[1:n+1].mean()
        return float(s.iloc[n:].ewm(alpha=1/n,adjust=False).mean().iloc[-1])
    delta=c.diff()
    u,v=w(delta.clip(lower=0)),w((-delta).clip(lower=0))
    up,dn=w(delta.clip(lower=0),7),w((-delta).clip(lower=0),7)
    tr=pd.concat([f.high-f.low,(f.high-c.shift()).abs(),(f.low-c.shift()).abs()],axis=1).max(axis=1)
    today=f[f.date.dt.date==end.date()]
    return dict(bars[-1],st=float(f.supertrend.iloc[-1]),direction=int(f.direction.iloc[-1]),
                atr=w(tr),rsi7=100*up/(up+dn) if up+dn else None,rsi=100*u/(u+v) if u+v else None,
                twap=float(((today.high+today.low+today.close)/3).mean()))
