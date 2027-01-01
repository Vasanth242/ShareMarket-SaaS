"""Independent spot-only first-touch streams. No implied option executions."""
from .engine import STEP,stamp
import pandas as pd

def replay(n,frame,marks):
    bars=sorted((m for (name,_),m in marks.items() if name==n),key=lambda m:m['available'])
    if not bars:return []
    tol=0 if n=='SENSEX' else .0002
    rules={'unfiltered':(0,999999),'body_only':(50,999999),'atr_only':(0,2),
           'baseline':(50,2),'body30':(30,2),'body40':(40,2),'body70':(70,2),
           'atr1.5':(50,1.5),'atr2.5':(50,2.5),'late_allowed':(50,2)}
    states={key:{} for key in rules}
    out=[]
    i=0
    prev=''
    for q in frame.itertuples():
        if q.t<prev or not q.ltp or q.ltp<=0: continue
        prev=q.t
        while i<len(bars) and bars[i]['available']<=q.processed:
            b=bars[i]
            i+=1
            d=b['direction']
            touched=(b['low']<=b['st']*(1+tol) if d==1 else b['high']>=b['st']*(1-tol))
            for key,s in states.items():
                if s.get('trade') or b['t']<=s.get('blocked',''): continue
                if 'mark' in s:
                    if d!=s['d'] and s['d']*(b['close']-s['sl'])<0:
                        s.clear()
                        s['blocked']=b['t']
                    continue
                if touched and d*(b['close']-b['st'])>0 and b['high']>b['low']:
                    s.update(mark=b['t'],d=d,sl=b['low'] if d==1 else b['high'],
                             level=b['high'] if d==1 else b['low'],body=b['body_pct'])
        if not i: continue
        for key,s in states.items():
            if 'mark' not in s: continue
            d=s['d']
            if 'trade' in s:
                r=s['trade']
                move=d*(q.ltp-r['entry'])/r['risk']
                r['max_R']=max(r['max_R'],move)
                r['min_R']=min(r['min_R'],move)
                for k in range(1,6):
                    if move>=k-1e-9:r.setdefault('hit_'+str(k),q.t)
                if move<=-1+1e-9 or q.t[11:16]>='15:25':
                    r.update(exit=q.t,exit_R=move,status='SL' if move<=-1+1e-9 else 'EOD')
                    s.clear()
                    s['blocked']=q.t
                continue
            if q.t[11:16]>=('15:25' if key=='late_allowed' else '14:00'):
                s.clear()
                continue
            if d*(q.ltp-s['level'])<=0: continue
            if not STEP<=stamp(q.t)-stamp(b['t'])<2*STEP:
                s.clear()
                s['blocked']=q.t
                continue
            risk=abs(q.ltp-s['sl'])
            ratio=risk/b['atr']
            body,limit=rules[key]
            if s['body']+1e-8<body or ratio>=limit:
                s.clear()
                s['blocked']=q.t
                continue
            s['trade']=dict(index=n,model=key,side='CE' if d==1 else 'PE',mark=s['mark'],body_pct=s['body'],
               entry_time=q.t,entry=q.ltp,sl=s['sl'],risk=risk,risk_ATR=ratio,rsi=b['rsi'],twap=b['twap'],
               max_R=0,min_R=0,status='unresolved')
            out.append(s['trade'])
    return out
