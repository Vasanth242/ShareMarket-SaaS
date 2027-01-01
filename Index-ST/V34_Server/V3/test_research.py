import unittest,tempfile,queue
from pathlib import Path
import pandas as pd
from .test_v3 import T,U,D,M,B,OB
from .journal import Journal
from .run import Adapter
from .research import Recorder
from .analysis import report

class Research(unittest.TestCase):
    def setUp(self):
        self.j=Journal(':memory:',T.date(),M)
        self.addCleanup(self.j.db.close)
        self.r=Recorder(self.j,{1:'NIFTY'},M)
        self.a=Adapter(self.j,{1:'NIFTY'},queue.Queue())
        self.a.connected=True
    def tick(self,t,price=None):
        x=dict(instrument_token=1 if price is None else 25050,exchange_timestamp=t,last_price=price or 25031)
        if price: x.update(depth=dict(buy=[dict(price=price,quantity=100)],sell=[dict(price=price+.05,quantity=100)]))
        self.a.tick(x,t)
    def test_roundtrip(self):
        e=self.j.engines['NIFTY']
        bar=dict(B,st=25005)
        self.r.history(1,U,[dict(bar,date=T)],U,bar)
        e.bar(T,bar)
        self.tick(U)
        self.assertIn(25050,self.r.extra)
        e.option_bar(25050,T,OB,U)
        self.tick(U,154.95)
        self.tick(U+D,172)
        self.tick(U+2*D,190)
        self.tick(U+3*D,130)
        self.j.save()
        with tempfile.TemporaryDirectory() as d:
            rows=report(self.j.db,self.j.day,Path(d))
            self.assertTrue(rows)
            x=pd.read_csv(Path(d)/'excursions.csv')
            x=x[x.trade.str.contains('-PT5-') & (x.policy=='DUAL') & (x.market=='option')]
            self.assertTrue(pd.isna(x[x.window=='active'].iloc[0].time_2R))
            self.assertTrue(pd.notna(x[x.window=='after_exit'].iloc[0].time_2R))
            self.assertEqual(len(pd.read_csv(Path(d)/'shadow_exits.csv')),6)
            self.assertTrue((Path(d)/'overview.html').exists())
    def test_filters(self):
        from .filters import replay
        frame=pd.DataFrame([dict(t=t.isoformat(),processed=t.isoformat(),ltp=x) for t,x in [(U,25031),(U+D,25082),(U+2*D,25000)]])
        bar=dict(B,t=T.isoformat(),available=U.isoformat(),body_pct=35)
        rows=replay('NIFTY',frame,{('NIFTY',T.isoformat()):bar})
        self.assertEqual({r['model'] for r in rows},{'unfiltered','atr_only','body30'})
        self.assertTrue(all('hit_2' in r and r['status']=='SL' for r in rows))
    def test_history(self):
        from .engine import STEP
        rows=[dict(B,date=T-i*STEP) for i in range(20,-1,-1)]
        self.a.history(1,T+STEP,rows,U)
        self.j.save()
        self.assertEqual(self.j.db.execute('select count(*) from signals').fetchone()[0],1)
        self.assertEqual(self.j.db.execute('select count(*) from history5').fetchone()[0],21)
    def test_restart(self):
        self.tick(U)
        self.j.save()
        self.r=Recorder(self.j,{1:'NIFTY'},M)
        self.tick(U+D)
        self.j.save()
        self.assertEqual(self.r.seq,2)
    def test_no_trades(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(report(self.j.db,self.j.day,Path(d)),[])
