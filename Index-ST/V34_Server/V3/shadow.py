"""Counterfactual exits on the same recorded PT1 / PT7 entries only."""
from .engine import fees

def scenarios(c,bid,spot,p,db,day):
    indexes=c['index']
    hi=c['score']>=2
    body=c['body_pct']>=70-1e-8
    combo=['1','2','ST'] if hi and body else ['1','2'] if hi else ['1','1'] if indexes=='NIFTY' and body else ['1']
    if indexes=='SENSEX': combo=(['1','ST'] if hi else ['1']) if body else []
    models={'PT8':['1'],'PT9':['2'],'PT10':['1','2'],'PT11':['1','2','ST'],'PT12':['1','2','stairs'],'PT13':combo}
    breach=spot[p['d']*(spot.price-p['spot_sl'])<=0]
    stop=breach.seq.iloc[0] if len(breach) else float('inf')
    st=dict(db.execute("select t,direction from option_st where day=? and token=? order by rowid",(day,p['token'])))
    outcomes={}
    lock=None
    for q in bid.itertuples():
        price=round(q.price*100)
        r=(price-p['ask'])//p['risk']
        reason='spot' if q.seq>=stop else 'premium' if price<=p['sl'] else 'EOD' if q.t[11:16]>='15:25' else None
        for key in ('1','2','stairs','ST'):
            if key in outcomes: continue
            why=reason
            if not why and key in ('1','2') and r>=int(key): why=key+'R'
            if not why and lock is not None:
                if key=='stairs' and price<=p['ask']+lock*p['risk']: why='staircase'
                if key=='ST':
                    if price<=p['ask']: why='cost'
                    else:
                        available=[t for t in st if armed<t<=q.processed]
                        if available and st[max(available)]==-1: why='option_ST'
            if why: outcomes[key]=(price,why,q.t)
        if r>=2:
            if lock is None: armed=q.processed
            lock=max(lock or 0,r-2)
        if len(outcomes)==4: break
    for model,legs in models.items():
        if not legs: continue
        row=dict(trade=c['trade'],model=model,lots=len(legs),score=c['score'],index=indexes,body_pct=c['body_pct'],risk_ATR=c['risk_ATR'])
        net=0
        complete=True
        for i,key in enumerate(legs,1):
            if key not in outcomes:
                complete=False
                continue
            price,why,t=outcomes[key]
            if key=='ST' and lock is not None:
                from .engine import stamp,STEP
                start=stamp(armed)
                nxt=start.replace(minute=start.minute//5*5,second=0,microsecond=0)+STEP
                while nxt<stamp(t):
                    if not any(nxt<=stamp(at)<min(nxt+STEP,stamp(t)) for at in st):
                        complete=False
                        row['missing_ST']=True
                        break
                    nxt+=STEP
            net+=(price-p['ask'])*p['size']/100-fees(indexes,p['ask'],price,p['size'])
            row['exit_'+str(i)]=why
            row['time_'+str(i)]=t
            row['bid_'+str(i)]=price/100
        row['net_estimate']=round(net,2) if complete else None
        row['complete']=complete
        yield row
