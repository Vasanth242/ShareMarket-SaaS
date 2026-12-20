"""Supertrend using Wilder ATR seeded with the first-period true-range SMA."""
import numpy as np
import pandas as pd

def add_supertrend(df, period=10, multiplier=3.0):
    if period < 1 or multiplier <= 0:
        raise ValueError("period must be >= 1 and multiplier must be > 0")
    x=df.copy().reset_index(drop=True)
    required={"high","low","close"}
    missing=required-set(x.columns)
    if missing:
        raise ValueError(f"Missing OHLC columns: {sorted(missing)}")
    n=len(x)
    x["atr"]=np.nan
    x["supertrend"]=np.nan
    # Nullable direction: 1 bullish, -1 bearish, NA until ATR is initialized.
    x["direction"]=pd.Series([pd.NA]*n,dtype="Int64")
    if n == 0:
        return x
    high=pd.to_numeric(x["high"],errors="coerce")
    low=pd.to_numeric(x["low"],errors="coerce")
    close=pd.to_numeric(x["close"],errors="coerce")
    prev=close.shift(1)
    tr=pd.concat([high-low,(high-prev).abs(),(low-prev).abs()],axis=1).max(axis=1)
    atr=np.full(n,np.nan,dtype=float)
    valid=np.flatnonzero(tr.notna().to_numpy())
    if len(valid) < period:
        return x
    # Seed from the first period consecutive valid TR observations.
    seed_end=None
    for j in range(period-1,n):
        window=tr.iloc[j-period+1:j+1]
        if window.notna().all():
            seed_end=j; break
    if seed_end is None:
        return x
    atr[seed_end]=float(tr.iloc[seed_end-period+1:seed_end+1].mean())
    for i in range(seed_end+1,n):
        if pd.notna(tr.iloc[i]):
            atr[i]=((period-1)*atr[i-1]+float(tr.iloc[i]))/period
    x["atr"]=atr
    hl2=(high+low)/2
    basic_u=hl2+multiplier*x["atr"]
    basic_l=hl2-multiplier*x["atr"]
    fu=np.full(n,np.nan); fl=np.full(n,np.nan); st=np.full(n,np.nan)
    direction=np.full(n,np.nan)
    first=seed_end
    fu[first]=float(basic_u.iloc[first]); fl[first]=float(basic_l.iloc[first])
    direction[first]=1.0; st[first]=fl[first]
    for i in range(first+1,n):
        if not np.isfinite(atr[i]):
            continue
        prev_close=float(close.iloc[i-1])
        bu=float(basic_u.iloc[i]); bl=float(basic_l.iloc[i])
        fu[i]=bu if bu < fu[i-1] or prev_close > fu[i-1] else fu[i-1]
        fl[i]=bl if bl > fl[i-1] or prev_close < fl[i-1] else fl[i-1]
        if direction[i-1] == 1:
            direction[i]=-1 if float(close.iloc[i]) < fl[i] else 1
        else:
            direction[i]=1 if float(close.iloc[i]) > fu[i] else -1
        st[i]=fl[i] if direction[i] == 1 else fu[i]
    x["supertrend"]=st
    x["direction"]=pd.array([int(v) if np.isfinite(v) else pd.NA for v in direction],dtype="Int64")
    return x
