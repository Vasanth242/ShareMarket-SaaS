import unittest,queue,tempfile
from pathlib import Path
from .test_v3 import T,U,D,M,B,OB,STEP
from .journal import Journal
from .research import Recorder
from .run import Adapter
from .desk import Desk
from .archive import archive
from .analysis import report

class Paper(unittest.TestCase):
    def setUp(self):
        self.j=Journal(":memory:",T.date(),M)
        self.addCleanup(self.j.db.close)
        self.rec=Recorder(self.j,{1:"NIFTY"},M)
        self.a=Adapter(self.j,{1:"NIFTY"},queue.Queue())
        self.a.connected=True
        self.d=Desk(self.j)
        self.key="NIFTY-M11"
        self.t=U
        self.token=25000
        self.d.bar("NIFTY",T,dict(B,st=25006,open=25026),U)
        self.a.history(25000,T+STEP,[dict(OB,date=T,high=35.35,low=21,open=32.75,close=25.75)],U)

    def spot(self,v):
        self.a.tick(dict(instrument_token=1,last_price=v,exchange_timestamp=self.t),self.t)

    def opt(self,v,qty=500,age=0):
        self.a.tick(dict(instrument_token=self.token,last_price=v,exchange_timestamp=self.t,
            last_trade_time=self.t-age*D,depth=dict(buy=[dict(price=v,quantity=qty)],sell=[dict(price=v,quantity=qty)])),self.t)

    def buy(self):
        self.spot(25031)
        self.opt(40.75)
        return self.d.books[self.key]

    def test_preview(self):
        self.j.save()
        out=self.j.db.execute("select body from outbox").fetchall()
        self.assertEqual(len(out),1)
        for part in ("₹952.25","₹2,856.75","₹20.75","10:15","10:20","25,030","25,006","N25000CE"):
            self.assertIn(part,out[0][0])
        self.assertNotIn("PT",out[0][0])
        self.assertEqual(len(self.rec.extra),4)

    def test_retrace_and_fresh(self):
        self.spot(25031)
        self.spot(25030)
        self.opt(40.75)
        self.assertNotIn("entry",self.d.books[self.key])
        self.t+=4*D
        self.spot(25031)
        self.opt(40.75,age=5)
        self.opt(40.75,qty=65)
        self.opt(35.35)
        self.assertNotIn("entry",self.d.books[self.key])
        self.opt(40.75)
        self.assertEqual(self.d.books[self.key]["r"],2000)

    def test_pe(self):
        self.d.books.clear()
        self.d.bar("NIFTY",T+STEP,dict(B,direction=-1,st=25030),U+STEP)
        self.token=25051
        self.t+=STEP
        self.d.history(self.token,[dict(OB,date=T+STEP)],self.t)
        self.opt(153)
        self.spot(25006)
        self.assertNotIn("entry",self.d.books[self.key])
        self.spot(25005)
        self.assertEqual(self.d.books[self.key]["entry"],15300)

    def test_trail(self):
        p=self.buy()
        for v,remaining,sl in [(60.75,2,4075),(80.75,1,6075),(100.75,1,8075)]:
            self.t+=D
            self.opt(v)
            self.assertEqual((p["left"],p["trail"]),(remaining,sl))
        self.opt(80.75)
        self.assertEqual(p["gross"],6500)
        self.assertAlmostEqual(p["net"],p["gross"]-p["fees"]-195)
        self.j.save()
        self.d.finish()
        self.d.finish()
        self.assertIn("1/1 wins",self.j.summary())
        self.assertEqual(self.j.db.execute("select count(*) from outbox").fetchone()[0],7)
        with tempfile.TemporaryDirectory() as folder:
            report(self.j.db,self.j.day,Path(folder))
            self.assertIn("6500", (Path(folder)/"paper_trades.csv").read_text())

    def test_cost(self):
        p=self.buy()
        self.opt(60.75)
        self.opt(40.75)
        self.assertEqual(p["gross"],1300)
        self.assertEqual(p["left"],0)

    def test_gap(self):
        p=self.buy()
        self.opt(105)
        self.assertEqual(p["left"],1)
        self.assertEqual(p["trail"],8075)
        self.opt(75)
        self.assertEqual(p["sales"][-1]["price"],7500)

    def test_restart_stop(self):
        self.buy()
        self.j.save()
        self.d=Desk(self.j)
        self.spot(25006)
        self.assertIn(self.key,self.d.books)
        self.opt(30)
        self.assertNotIn(self.key,self.d.books)
        self.assertIn("NIFTY-premium_stop",self.d.books)

    def test_cutoff(self):
        self.d.clock(U.replace(hour=15,minute=0,second=0))
        self.assertFalse(self.d.books)

    def test_cancel(self):
        self.spot(24999)
        self.d.bar("NIFTY",T+STEP,dict(B,low=24990,close=25000),U+STEP)
        self.assertEqual(self.d.books[self.key]["mark"],T.isoformat())
        self.d.bar("NIFTY",T+2*STEP,dict(B,low=24990,close=25000,direction=-1),U+2*STEP)
        self.assertFalse(self.d.books)

    def test_eod(self):
        p=self.buy()
        self.t=U.replace(hour=15,minute=25)
        self.d.clock(self.t)
        self.assertEqual(p["left"],3)
        self.opt(50)
        self.assertEqual(p["pending"],"EOD")
        self.assertEqual(p["left"],0)

    def test_periods(self):
        self.j.save()
        self.j.day="2027-01-04"
        self.d.catch_up()
        self.d.catch_up()
        self.assertEqual(self.j.db.execute("select count(*) from announcements").fetchone()[0],2)

    def test_missing_last_trade_time(self):
        self.spot(25031)
        self.a.tick(dict(instrument_token=25000,last_price=41,exchange_timestamp=U,
            depth=dict(buy=[dict(price=40,quantity=500)],sell=[dict(price=41,quantity=500)])),U)
        self.assertNotIn("entry",self.d.books[self.key])

    def test_feed_reset(self):
        self.spot(25031)
        self.d.reset()
        self.opt(41)
        self.assertNotIn("entry",self.d.books[self.key])

    def test_archive(self):
        class Fake:
            def historical_data(self,tok,start,end,interval,oi):
                return [dict(OB,date=start,oi=5),dict(OB,date=end)]
        archive(self.j,Fake(),lambda _:None)
        self.assertEqual(self.j.db.execute("select count(*) from candles").fetchone()[0],10)
        self.assertEqual(self.j.db.execute("select count(*) from coverage32 where received<expected").fetchone()[0],10)


    def cushion_start(self):
        self.d.books.clear()
        self.d.end.clear()
        self.d.events.clear()
        self.d.alerts.clear()
        self.bar_at(0,25006,25004)
        self.d.history(25000,[dict(OB,date=T,high=35.35,low=21)],U)

    def bar_at(self,i,low,st,atr=40):
        self.t=U+i*STEP
        self.d.bar("NIFTY",T+i*STEP,dict(B,low=low,st=st,high=low+24,open=low+2,close=low+20,atr=atr),self.t)

    def test_wait_and_clean(self):
        self.cushion_start()
        self.buy()
        self.assertNotIn('entry',self.d.books['NIFTY-M10D'])
        self.assertEqual(len(self.d.alerts),2)
        self.assertIn('BUY',self.d.alerts[1])
        self.assertIn('Cushion',self.d.alerts[0])
        self.bar_at(1,25010,25004)
        self.buy()
        self.assertEqual(self.d.books['NIFTY-M10D']['left'],3)

    def test_closer_changes_strike(self):
        self.cushion_start()
        self.bar_at(1,25026,25025)
        p=self.d.books[self.key]
        self.assertEqual(p['token'],25050)
        self.assertEqual(self.d.books['NIFTY-M10A']['token'],25000)
        self.assertNotIn('oh',p)
        self.d.history(25050,[dict(OB,date=T+STEP)],self.t)
        self.assertEqual(p['oh'],15200)
        self.assertEqual(p['stop'],13860)
        self.assertIn('Updated',self.d.alerts[-1])
        self.bar_at(2,25028,25027)
        self.bar_at(3,25029,25027)
        self.assertEqual(p['mark'],(T+STEP).isoformat())
        self.assertFalse(p['observe'])
        self.assertTrue(self.d.books['NIFTY-M10D']['observe'])
        self.bar_at(4,25030,25026)
        self.assertFalse(p['observe'])

    def test_exact_upgrade(self):
        self.cushion_start()
        self.bar_at(1,25002,25004)
        p=self.d.books[self.key]
        self.assertFalse(p['observe'])
        self.d.history(25000,[dict(OB,date=T+STEP)],self.t)
        self.spot(25031)
        self.opt(154)
        self.assertEqual(p['entry'],15400)

    def test_rearm(self):
        self.cushion_start()
        self.bar_at(1,25010,25004)
        self.bar_at(2,25006,25004)
        self.buy()
        self.assertNotIn('entry',self.d.books['NIFTY-M10D'])
        self.assertIn('entry',self.d.books['NIFTY-M9'])

    def test_retry_after_premium_stop(self):
        self.cushion_start()
        self.bar_at(1,25010,25004)
        self.buy()
        self.opt(20)
        self.assertIn(self.key,self.d.retries)
        self.j.save()
        self.d=Desk(self.j)
        self.bar_at(2,25007,25008)
        p=self.d.books[self.key]
        self.assertTrue(p['reentry'])
        self.d.history(25000,[dict(OB,date=T+2*STEP)],self.t)
        self.spot(25033)
        self.opt(155)
        self.assertEqual(p['left'],3)
        self.opt(130)
        self.assertNotIn(self.key,self.d.retries)
        self.assertLess(p['idea_net'],p['net'])

    def test_no_retry_after_spot(self):
        self.cushion_start()
        self.bar_at(1,25010,25004)
        self.buy()
        self.spot(25005)
        self.assertNotIn(self.key,self.d.retries)
        self.assertNotIn(self.key,self.d.books)

    def test_atr_cap(self):
        self.d.books.clear()
        self.d.end.clear()
        self.bar_at(0,25006,25004,10)
        self.assertNotIn(self.key,self.d.books)
        self.assertIn('NIFTY-M3',self.d.books)

    def test_bearish_nearer(self):
        self.d.books.clear()
        self.d.end.clear()
        for i,h in enumerate((25030,25031)):
            self.d.bar('NIFTY',T+i*STEP,dict(B,direction=-1,high=h,st=25032),U+i*STEP)
        p=self.d.books[self.key]
        self.assertEqual((p['gap'],p['token'],p['level']),(1,25051,25006))

    def test_restart_observation(self):
        self.cushion_start()
        self.j.save()
        self.d=Desk(self.j)
        self.assertFalse(self.d.books[self.key]['observe'])
        self.assertTrue(self.d.books['NIFTY-M10D']['observe'])
        self.bar_at(1,25005,25004)
        self.assertEqual(self.d.books[self.key]['gap'],1)

    def test_immediate_dual(self):
        self.cushion_start()
        self.assertNotIn('Observe',self.d.alerts[0])
        self.spot(25031)
        self.opt(35.35)
        self.assertNotIn('entry',self.d.books[self.key])
        self.opt(36)
        p=self.d.books[self.key]
        self.assertEqual(p['entry'],3600)
        self.assertNotIn('entry',self.d.books['NIFTY-M10D'])
        self.bar_at(1,25002,25004)
        self.assertEqual(self.d.books[self.key]['mark'],T.isoformat())
        self.assertEqual(self.d.books[self.key]['entry'],3600)

    def test_nearer_no_delay(self):
        self.cushion_start()
        self.bar_at(1,25005,25004)
        self.spot(25031)
        self.opt(154)
        self.assertNotIn('entry',self.d.books[self.key])
        self.d.history(25000,[dict(OB,date=T+STEP)],self.t)
        self.assertEqual(self.d.books[self.key]['entry'],15400)
        self.assertEqual(self.d.books[self.key]['mark'],(T+STEP).isoformat())
