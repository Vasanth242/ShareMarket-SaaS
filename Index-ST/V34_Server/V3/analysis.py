"""Read-only post-session analysis. Only observed prices are used."""
from pathlib import Path
import json,sqlite3,sys
from datetime import datetime,date,timedelta
import pandas as pd
from .engine import IST,stamp,STEP,fees

def features(db,day,universe):
    result={}
    for tok,n in universe.items():
        rows=db.execute("select t,h,l,c,o from history5 where day=? and token=? order by t",(day,tok)).fetchall()
        prev=[r for r in rows if r[0][:10]<day]
        today=[r for r in rows if r[0][:10]==day]
        ctx={}
        if prev:
            prev=[r for r in prev if r[0][:10]==prev[-1][0][:10]]
            h,l,c=max(r[1] for r in prev),min(r[2] for r in prev),prev[-1][3]
            pivot=(h+l+c)/3
            bc=(h+l)/2
            ctx=dict(prev_high=h,prev_low=l,prev_close=c,previous_bars=len(prev),pivot=pivot,
                     cpr_low=min(bc,2*pivot-bc),cpr_high=max(bc,2*pivot-bc),gap=today[0][4]-c if today else None)
            for i,k in enumerate((.382,.618,1),1):
                ctx['R'+str(i)]=pivot+k*(h-l)
                ctx['S'+str(i)]=pivot-k*(h-l)
        last=None
        age=0
        for t,at,raw in db.execute("select t,processed,fields from signals where day=? and name=? order by t,rowid",(day,n)):
            if (n,t) in result: continue
            b=json.loads(raw)
            o,h,l,c=[b[k] for k in ('open','high','low','close')]
            contiguous=last and stamp(last['t'])+STEP==stamp(t)
            age=age+1 if contiguous and last['direction']==b['direction'] else 1
            result[n,t]=dict(b,**ctx,t=t,name=n,available=at,observed_trend_bars=age,
                slope=b['st']-last['st'] if contiguous else None,body_pct=100*abs(c-o)/(h-l) if h>l else None,
                close_pct=100*(c-l)/(h-l) if h>l else None,upper_wick=h-max(c,o),lower_wick=min(c,o)-l)
            last=result[n,t]
    return result

def paths(frame,base,risk,d,start):
    if frame.empty or risk<=0: return {}
    r=d*(frame.price-base)/risk
    x=dict(max_R=r.max(),min_R=r.min(),best_time=frame.t.at[r.idxmax()],worst_time=frame.t.at[r.idxmin()],
           high=frame.price.max(),low=frame.price.min(),samples=len(frame))
    for k in range(1,6):
        hit=frame[r>=k-1e-9]
        if len(hit):
            t=hit.t.iloc[0]
            x[f'time_{k}R']=t
            x[f'seconds_{k}R']=(stamp(t)-stamp(start)).total_seconds()
    return x

def report(db,day,folder):
    folder.mkdir(exist_ok=True,parents=True)
    def read(q,*args): return pd.read_sql_query(q,db,params=args)
    def save(name,data):
        f=pd.DataFrame(data)
        f.to_csv(folder/(name+'.csv'),index=False,encoding='utf-8-sig')
        return f
    for table in ('universe','health','history5'):
        save(table,read('select * from '+table+' where day=?',day))
    universe=dict(db.execute("select token,name from universe where day=? and side='SPOT'",(day,)))
    marks=features(db,day,universe)
    for b in marks.values():
        dist=(b['low']-b['st'] if b['direction']==1 else b['st']-b['high'])/b['st']*100
        b['distance_pct']=dist
        for cushion in (0,.005,.01,.015,.02,.025):
            b['touch_'+str(cushion)]=dist<=cushion and (b['close']-b['st'])*b['direction']>0
    save('indicators',list(marks.values()))
    tables={r[0] for r in db.execute("select name from sqlite_master where type='table'")}
    for table in ('coverage32','candles','paper_events'):
        if table in tables:
            save(table,read('select * from '+table+' where day=?',day))
    primary=[]
    if 'paper_events' in tables:
        results=[json.loads(r[0]) for r in db.execute("select payload from paper_events where day=? and kind='CLOSE'",(day,))]
        save('comparisons',results)
        if results:
            scored=pd.DataFrame(results)
            scored['wins']=scored.net>0
            save('strategy_summary',scored.groupby(['model','name']).agg(trades=('net','size'),wins=('wins','sum'),net=('net','sum')).reset_index())
            recovery=[]
            for p in results:
                if p['model']!='M11': continue
                end=p['sales'][-1]['time']
                token=next((k for k,v in universe.items() if v==p['name']),None)
                cut=db.execute("select min(processed) from ticks where day=? and token=? and processed>? and (ltp-?)*?<=0",
                               (day,token,end,p['opposite'],p['d'])).fetchone()[0] or day+'T15:25:00+05:30'
                peak,count=db.execute("select max(bid),count(bid) from ticks where day=? and token=? and processed>? and processed<?",
                                      (day,p['token'],end,cut)).fetchone()
                recovery.append(dict(symbol=p['symbol'],entry=p['at'],exit=end,reason=p['pending'],until=cut,quotes=count,
                                     best_bid=peak,post_exit_R=(peak*100-p['entry'])/p['r'] if peak else None,
                                     risk_lot=p['r']*p['size']/100,risk_total=3*p['r']*p['size']/100,idea_net=p['idea_net']))
            save('post_exit',recovery)
        primary=[r for r in results if r['model']=='M11']
        save('paper_trades',primary)
        candidates={}
        for tok,n,side,strike,expiry in db.execute("select token,name,side,strike,expiry from universe where day=? and side!='SPOT'",(day,)):
            candidates.setdefault((n,side),[]).append((expiry,strike,tok))
        comparison=[]
        for p in primary:
            side='CE' if p['d']==1 else 'PE'
            pool=candidates.get((p['name'],side),[])
            for label,ref in [('marked',p['opposite']),('supertrend',p['st']),('entry_spot',p['spot'])]:
                if not pool: continue
                exp,k,tok=min(pool,key=lambda x:(x[0],abs(x[1]-ref),-x[1]))
                comparison.append(dict(mark=p['mark'],name=p['name'],side=side,method=label,reference=ref,strike=k,token=tok,expiry=exp))
        save('strike_comparison',comparison)
    events=[json.loads(r[0]) for r in db.execute("select payload from events where substr(json_extract(payload,'$.time'),1,10)=? order by seq",(day,))]
    save('events',pd.json_normalize(events))
    exits={(e['trade'],e['policy']):e for e in events if e['kind']=='EXIT'}
    breaks={(e['index'],e['portfolio'],e['mark']):e for e in events if e['kind']=='BREAKOUT'}
    entries=[e for e in events if e['kind']=='ENTRY']
    minutes=[]
    coverage=[]
    cache={}
    wanted=set(universe)|{e['position']['token'] for e in entries}
    for tok, in db.execute("select distinct token from ticks where day=?",(day,)):
        f=read('select * from ticks where day=? and token=? order by seq',day,tok)
        if tok in wanted: cache[tok]=f
        f['minute']=f.t.str[:16]
        f['ltp']=pd.to_numeric(f.ltp,errors='coerce').where(lambda s:s>0)
        minutes.append(f.groupby('minute',as_index=False).agg(token=('token','first'),open=('ltp','first'),high=('ltp','max'),
            low=('ltp','min'),close=('ltp','last'),last_bid=('bid','last'),last_ask=('ask','last'),oi=('oi','last'),
            cumulative_volume=('volume','last'),ticks=('seq','count')))
        coverage.append(dict(token=tok,index=universe.get(tok),first=f.t.iloc[0],last=f.t.iloc[-1],ticks=len(f),
            observed_minutes=f.minute.nunique(),largest_gap_seconds=pd.to_datetime(f.t,format='ISO8601').diff().dt.total_seconds().max()))
    save('coverage',coverage)
    save('minutes_IST',pd.concat(minutes) if minutes else [])
    from .filters import replay
    trials=save('spot_filter_trials',[r for tok,n in universe.items() if tok in cache for r in replay(n,cache[tok],marks)])
    if len(trials):
        known=trials[trials.status!='unresolved'].copy()
        for k in range(1,6):
            known['pct_'+str(k)+'R']=100*known.get('hit_'+str(k),pd.Series(index=known.index,dtype=object)).notna()
        save('spot_filter_summary',known.groupby(['index','model','side']).agg(
            resolved=('status','size'),**{'pct_'+str(k)+'R':('pct_'+str(k)+'R','mean') for k in range(1,6)}).reset_index())
    outcomes=[]
    moves=[]
    shadow=[]
    for e in entries:
        p=e['position']
        n=e['index']
        seq=e['feed_seq']
        tok=p['token']
        b=breaks[n,p['pt'],p['mark']]
        m=marks.get((n,p['mark']),{})
        opt=cache[tok]
        fill=opt.loc[opt.seq==seq].iloc[0]
        bid=opt.loc[(opt.seq>=seq)&(opt.t>=p['entry'])&(opt.bid>0)].copy()
        bid['price']=bid.bid
        bid=bid[(bid.t==bid.t.cummax()) & ((bid.price/p['tick']-(bid.price/p['tick']).round()).abs()<1e-6)]
        s=cache[next(k for k,v in universe.items() if v==n)]
        spot=s.loc[(s.seq>seq)&(s.ltp>0)].copy()
        spot['price']=spot.ltp
        spot=spot[spot.t==spot.t.cummax()]
        trigger=stamp(b['trigger'])
        common=dict(trade=p['id'],index=n,portfolio=p['pt'],side='CE' if p['d']==1 else 'PE',
            symbol=p['symbol'],token=tok,expiry=p['expiry'],DTE=(date.fromisoformat(p['expiry'])-date.fromisoformat(day)).days,
            strike=p['strike'],size=p['size'],lots=p['lots'],qty=p['qty'],score=p['score'],mark=p['mark'],
            trigger=b['trigger'],entry=p['entry'],entry_spot=p['entry_spot'],breakout_spot=p['spot'],spot_sl=p['spot_sl'],
            ask=p['ask']/100,initial_bid=fill.bid,spread=fill.ask-fill.bid,ask_depth=fill.aq,depth_short=fill.aq<p['qty'],
            premium_sl=p['sl']/100,option_low=p['low']/100,risk=p['risk']/100,planned_INR=p['risk']*p['qty']/100,
            wait_s=(trigger-stamp(p['mark'])-STEP).total_seconds(),fill_s=(stamp(p['entry'])-trigger).total_seconds(),
            processing_age_s=(stamp(fill.processed)-stamp(fill.t)).total_seconds(),body_pct=100*b['body'],risk_ATR=b['ratio'],
            morning=trigger.hour<12,fast=trigger<stamp(p['mark'])+2*STEP,small_risk=b['ratio']<1,
            **b['indicators'],**{'mark_'+k:v for k,v in m.items()})
        for policy in ('DUAL','SPOT','PREMIUM'):
            x=exits.get((p['id'],policy),{})
            end=x.get('feed_seq',float('inf'))
            at=s[s.seq<=end]
            row=dict(common,policy=policy,status='closed' if x else 'unresolved')
            if x:
                turnover=(x['ask']+x['bid'])*p['qty']/100
                exch=turnover*(.000325 if n=='SENSEX' else .0003553)
                row.update(exit=x['time'],exit_bid=x['bid']/100,exit_spot=at.ltp.iloc[-1] if len(at) else None,
                    spot_asof=at.t.iloc[-1] if len(at) else None,reason=x['reason'],gross=x['gross'],fees=x['fees'],net=x['net'],
                    brokerage=40,exchange=exch,sebi=turnover*.000001,gst=.18*(40+exch+turnover*.000001),
                    stt=x['bid']/100*p['qty']*.0015,stamp=x['ask']/100*p['qty']*.00003,exit_R=x['R'])
            outcomes.append(row)
            for kind,f,base,risk,d in [('option',bid,p['ask']/100,p['risk']/100,1),('spot',spot,p['entry_spot'],abs(p['entry_spot']-p['spot_sl']),p['d'])]:
                stops=f[d*(f.price-base)<=-risk+1e-9]
                cut=stops.seq.iloc[0] if len(stops) else float('inf')
                for window,part in [('active',f[f.seq<=end]),('after_exit',f[f.seq>end]),('to_original_stop',f[f.seq<=cut]),('all_observed',f)]:
                    if window=='after_exit' and not x: continue
                    moves.append(dict(trade=p['id'],policy=policy,market=kind,window=window,closed=bool(x),
                        first_original_stop=stops.t.iloc[0] if len(stops) else None,**paths(part,base,risk,d,p['entry'])))
        if p['pt'] in ('PT1','PT7'):
            from .shadow import scenarios
            shadow.extend(scenarios(common,bid,spot,p,db,day))
    save('excursions',moves)
    save('shadow_exits',shadow)
    trades=save('trades',outcomes)
    html='<meta charset="utf-8"><h1>Paper research '+day+' IST</h1><p>Estimated INR. Portfolios and policies overlap. Check coverage and health before interpreting results.</p>'
    if primary:
        html+=pd.DataFrame(primary)[['symbol','at','entry','stage','peak','gross','fees','slip','net']].rename(columns={'entry':'entry_paise'}).to_html(index=False)
    else: html+='<p>No completed primary trades.</p>'
    html+='<h2>Background comparisons</h2>'
    if len(trades):
        totals=trades.groupby(['index','portfolio','policy']).agg(entries=('trade','size'),closed=('net','count'),net=('net',lambda x:x.sum(min_count=1)),wins=('net',lambda x:(x>0).sum())).reset_index()
        totals['win_pct']=100*totals.wins/totals.closed.where(totals.closed>0)
        save('summary',totals)
        html+=totals.round(2).to_html(index=False)
    else: html+='<p>No paper entries observed.</p>'
    html+='<h2>Feed coverage</h2>'+pd.DataFrame(coverage).to_html(index=False)
    (folder/'overview.html').write_text(html,encoding='utf-8')
    return outcomes

def main(session=None):
    day=session or (date.fromisoformat(sys.argv[1]).isoformat() if len(sys.argv)>1 else str(datetime.now(IST).date()))
    if (Path(__file__).parent/'runtime.py').exists():
        from .runtime import database
        file=database()
    else: file=Path(__file__).with_name('v3.sqlite3')
    out=file.parent/'reports'/day
    db=sqlite3.connect(file.resolve().as_uri()+'?mode=ro',uri=True)
    try:
        db.execute('BEGIN')
        if not db.execute('select 1 from universe where day=? limit 1',(day,)).fetchone(): raise SystemExit('No recorded session for '+day)
        report(db,day,out)
        start=date.fromisoformat(day)
        start-=timedelta(days=start.weekday())
        rows=[json.loads(r[0]) for r in db.execute("select payload from events where json_extract(payload,'$.kind')='EXIT' and substr(json_extract(payload,'$.time'),1,10) between ? and ?",(str(start),day))]
        if rows:
            pd.DataFrame(rows).groupby(['index','portfolio','policy']).agg(closed=('net','size'),net=('net','sum'),wins=('net',lambda s:(s>0).sum())).to_csv(out/'week_to_date.csv')
        print('Reports:',out)
    finally: db.close()
if __name__=='__main__': main()
