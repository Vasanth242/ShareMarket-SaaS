import unittest,queue
from datetime import datetime,timedelta
from .engine import Engine,levels,contract,IST,STEP
from .journal import Journal
from .run import Adapter
from .bars import completed

T=datetime(2026,12,28,10,15,tzinfo=IST)
B=dict(open=25007,high=25030,low=25006,close=25026,atr=40,direction=1,st=25001,rsi=51,twap=25010)
OB=dict(open=145,high=152,low=140,close=150,volume=100)
M=[dict(name='NIFTY',exchange='NFO',strike=k,tradingsymbol=f'N{k}{s}',instrument_type=s,
        lot_size=65,tick_size=.05,expiry='2026-12-29',instrument_token=k+(s=='PE')) for k in (25000,25050) for s in ('CE','PE')]
U=T+STEP+timedelta(seconds=30)
D=timedelta(seconds=1)


class TestV3(unittest.TestCase):
    def setUp(self):
        self.j=Journal(':memory:',T.date(),M)
        self.addCleanup(self.j.db.close)
        self.e=self.j.engines['NIFTY']
        self.s=self.e.s

    def setup(self):
        self.e.bar(T,B)
        self.e.spot(U,25031)

    def start(self):
        self.setup()
        self.e.option_bar(25050,T,OB,U)
        self.e.quote(25050,U,154.95,155)
        return self.s['records'][self.s['active']['PT2']]

    def test_round(self):
        self.assertEqual(levels(143.35,155,.05),(14190,1310))
        self.assertEqual(levels(140,155,.10),(13860,1640))
        for low,ask in [(140,130),(140,155.01)]:
            with self.assertRaises(ValueError):levels(low,ask,.05)

    def test_strike_at_breakout(self):
        self.setup()
        self.e.option_bar(25000,T,OB,U)
        self.e.option_bar(25050,T-STEP,OB,U)
        self.e.option_bar(25050,T,dict(OB,volume=0),U)
        self.e.quote(25050,U,154.95,155)
        self.assertFalse(self.s['active'])
        self.e.option_bar(25050,T,OB,U)
        self.e.quote(25050,U,154.95,155,U+D*4)
        self.assertFalse(self.s['active'])
        self.e.clock(U+6*D)
        self.assertFalse(self.s['setup'])

    def test_premium_first(self):
        p=self.start()
        self.assertEqual((p['sl'],p['risk'],p['qty'],p['score']),(13860,1640,195,3))
        self.e.quote(25050,U+D,137)
        self.assertEqual(p['legs']['DUAL']['reason'],'PREMIUM_SL')
        self.assertEqual(p['legs']['DUAL']['gross'],-3510)
        self.assertNotIn('exit',p['legs']['SPOT'])
        self.e.spot(U+2*D,25005)
        self.e.quote(25050,U+3*D,144)
        self.assertEqual(p['legs']['SPOT']['reason'],'SPOT_SL')
        self.e.quote(25050,U+4*D,189)
        self.assertEqual(p['max_bid'],18900)
        self.assertEqual(p['legs']['DUAL']['price'],13700)

    def test_spot_first(self):
        p=self.start()
        self.e.spot(U+D,25006)
        self.e.quote(25050,U,146,147,U+D)
        self.assertNotIn('exit',p['legs']['DUAL'])
        self.e.quote(25050,U+2*D,143)
        self.assertEqual(p['legs']['DUAL']['reason'],'SPOT_SL')
        self.assertEqual(p['legs']['DUAL']['gross'],-2340)
        self.assertNotIn('exit',p['legs']['PREMIUM'])

    def test_targets_and_reversal(self):
        p=self.start()
        self.e.spot(U+D,25111)
        self.assertEqual(p['stage'],0)
        self.e.quote(25050,U+2*D,171.4)
        self.assertFalse(p['trail'])
        self.e.quote(25050,U+3*D,187.8)
        self.assertTrue(p['trail'])
        self.assertNotIn('PT6',self.s['active'])
        self.e.bar(T+STEP,dict(B,direction=-1,st=25050))
        self.e.quote(25050,T+2*STEP,181)
        self.assertEqual(p['legs']['DUAL']['reason'],'SPOT_ST')
        self.assertIn('PT3',self.s['active'])
        self.e.option_bar(25050,T+2*STEP,dict(OB,direction=-1),T+3*STEP)
        self.e.quote(25050,T+3*STEP,180)
        self.assertNotIn('PT3',self.s['active'])

    def test_trailing(self):
        p=self.start()
        self.e.quote(25050,U+D,188)
        self.e.quote(25050,U+2*D,154)
        self.assertEqual(p['legs']['DUAL']['reason'],'COST_SL')
        self.assertEqual(p['legs']['DUAL']['gross'],-195)

    def test_pe(self):
        self.e.bar(T,dict(B,direction=-1,st=25031,open=25027,close=25008))
        self.e.spot(U,25005)
        self.e.option_bar(25001,T,OB,U)
        self.e.quote(25001,U,154.95,155)
        p=self.s['records'][self.s['active']['PT2']]
        self.assertEqual(p['sl'],13860)
        self.e.spot(U+D,25031)
        self.e.quote(25001,U+2*D,145)
        self.assertEqual(p['legs']['DUAL']['reason'],'SPOT_SL')

    def test_ordinary(self):
        t=T.replace(hour=12)
        self.e.bar(t,dict(B,atr=20))
        self.e.bar(t+STEP,dict(B,atr=20))
        now=t+2*STEP+D
        self.e.spot(now,25031)
        self.e.option_bar(25050,t,OB,now)
        self.e.quote(25050,now,154.95,155)
        p=self.s['records'][self.s['active']['PT2']]
        self.assertEqual((p['score'],p['lots'],p['target']),(0,1,1))
        self.e.quote(25050,now+D,171.4)
        self.assertEqual(p['legs']['DUAL']['reason'],'TARGET')

    def test_eod_outbox(self):
        p=self.start()
        end=T.replace(hour=15,minute=25)
        self.e.clock(end)
        self.e.quote(25050,end,156)
        self.assertEqual(p['legs']['DUAL']['reason'],'EOD')
        self.j.save()
        self.assertIn('PT2 • 1 exits',self.j.summary())
        out=' '.join(r[0] for r in self.j.db.execute('select body from outbox'))
        self.assertIn('₹138.60',out)
        self.assertIn('₹187.80',out)
        self.assertNotIn('PT3',out)

    def test_option_c(self):
        self.e.bar(T,B)
        self.e.spot(T+STEP+D,25000)
        self.assertIn('PT2',self.s['setup'])
        self.e.bar(T+STEP,dict(B,low=24990,close=25000,direction=-1))
        self.assertNotIn('PT2',self.s['setup'])

    def test_ticks(self):
        a=Adapter(self.j,{1:'NIFTY'},queue.Queue())
        a.connected=True
        self.e.bar(T,B)
        a.tick(dict(instrument_token=1,exchange_timestamp=U,last_price=25031),U)
        self.assertIn(25050,a.monitor(U))
        a.history(25050,T+STEP,[dict(OB,date=T)],U)
        a.tick(dict(instrument_token=25050,exchange_timestamp=U,depth=dict(buy=[dict(price=154,quantity=300)],sell=[dict(price=155,quantity=300)])),U)
        self.assertIn('PT2',self.s['active'])
        self.j.save()

    def test_indicators(self):
        rows=[dict(B,date=T-i*STEP) for i in range(20,-1,-1)]
        b=completed(rows,T+STEP)
        self.assertEqual(b['atr'],24)
        self.assertEqual(b['direction'],1)

    def test_compare_after_close(self):
        from .report import comparisons
        p=self.start()
        self.e.quote(25050,U+D,138)
        self.e.quote(25050,U+2*D,190)
        self.e.quote(25050,T.replace(hour=15,minute=25),180)
        self.j.save()
        rows=[r for r in comparisons(self.j.db,str(T.date())) if r['trade']==p['id']]
        self.assertEqual(len(rows),3)
        self.assertEqual(rows[0]['later_2R'],1)
        self.assertLess(rows[-1]['dual_minus_policy'],0)

    def test_outbox_retry(self):
        from .relay import deliver
        self.start()
        self.j.save()
        sent=[]
        self.assertFalse(deliver(self.j.db,lambda m:False))
        deliver(self.j.db,lambda m:sent.append(m) or True)
        n=len(sent)
        self.assertGreater(n,0)
        deliver(self.j.db,lambda m:sent.append(m) or True)
        self.assertEqual(len(sent),n)

    def test_restore(self):
        import json
        p=self.start()
        self.e.spot(U+D,25006)
        self.j.save()
        data=self.j.db.execute("SELECT payload FROM snapshots WHERE name='NIFTY'").fetchone()[0]
        e=Engine("NIFTY",T.date(),M,self.j.pending.append,json.loads(data))
        e.quote(25050,U+2*D,141)
        self.assertEqual(e.s['records'][p['id']]['legs']['DUAL']['reason'],'SPOT_SL')
        self.assertNotIn('PT2',e.s['active'])
