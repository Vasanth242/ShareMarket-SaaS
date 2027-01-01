import json,os,queue,tempfile,time,unittest
from datetime import datetime,timedelta
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo
from .runtime import IST,approved,ticker_time,daily_pair,singleton,pin_clock
from .run import Adapter,bucket
from .journal import Journal
from .report import export
from .test_v3 import B,OB,M,T,U,D,STEP
ZONES=["UTC","Asia/Kolkata","Europe/Berlin","America/New_York","America/Los_Angeles","Pacific/Auckland","Pacific/Honolulu","Asia/Tokyo"]

class Server(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.cal=self.root/"sessions.txt"
        self.cal.write_text("2026-12-28\n2026-06-22\n")

    def test_calendar(self):
        for zone in ZONES:
            z=ZoneInfo(zone)
            for day in [T,T.replace(month=6,day=22)]:
                for h,m,yes in [(9,4,False),(9,5,True),(9,15,True),(15,29,True),(15,30,False)]:
                    t=day.replace(hour=h,minute=m).astimezone(z)
                    self.assertEqual(approved(t,self.cal),yes)
                    self.assertFalse(approved(t+timedelta(days=1),self.cal))
                    self.assertEqual(bucket(t).tzinfo,IST)
                    self.assertEqual(ticker_time(t.replace(tzinfo=None),z),t.astimezone(IST))
        with self.assertRaises(ValueError):
            approved(T.replace(tzinfo=None),self.cal)

    def test_identical_flow(self):
        transcripts=[]
        for zone in ZONES:
            z=ZoneInfo(zone)
            j=Journal(":memory:",T.date(),M)
            self.addCleanup(j.db.close)
            a=Adapter(j,{1:"NIFTY"},queue.Queue())
            a.connected=True
            def emit(tok,t,price):
                local=t.astimezone(z)
                raw=dict(instrument_token=tok,exchange_timestamp=local,last_price=price,
                         depth=dict(buy=[dict(price=price,quantity=500)],sell=[dict(price=price+.05,quantity=500)]))
                a.tick(raw,local)
            e=j.engines["NIFTY"]
            emit(1,T.replace(hour=9,minute=14),25000)
            self.assertIsNone(e.s["spot"])
            e.bar(T,B)
            emit(1,U,25031)
            a.history(25050,(T+STEP).astimezone(z),[dict(OB,date=T.astimezone(z))],U.astimezone(z))
            emit(25050,U,154.95)
            self.assertIn("PT2",e.s["active"])
            emit(25050,U+D,171.40)
            end=T.replace(hour=15,minute=25)
            a.monitor((end-D).astimezone(z))
            p=e.s["records"][e.s["active"]["PT2"]]
            self.assertNotIn("pending",p["legs"]["DUAL"])
            a.monitor(end.astimezone(z))
            emit(25050,end,166)
            self.assertEqual(p["legs"]["DUAL"]["reason"],"EOD")
            self.assertEqual(p["legs"]["DUAL"]["exit"],end.isoformat())
            transcripts.append(json.dumps(j.pending,sort_keys=True))
            j.save()
            export(j.db,str(T.date()),self.root/"report.csv")
            self.assertIn("15:25:00+05:30",(self.root/"report.csv").read_text(encoding="utf-8-sig"))
            j.announce("summary","test")
            j.announce("summary","test")
            self.assertEqual(j.db.execute("SELECT COUNT(*) FROM outbox WHERE body='test'").fetchone()[0],1)
        self.assertEqual(len(set(transcripts)),1)

    def test_cutoff(self):
        for zone in ZONES:
            j=Journal(":memory:",T.date(),M)
            self.addCleanup(j.db.close)
            a=Adapter(j,{1:"NIFTY"},queue.Queue())
            e=j.engines["NIFTY"]
            limit=T.replace(hour=14,minute=0)
            e.bar(limit-2*STEP,B)
            a.monitor((limit-D).astimezone(ZoneInfo(zone)))
            self.assertIn("PT2",e.s["setup"])
            a.monitor(limit.astimezone(ZoneInfo(zone)))
            self.assertFalse(e.s["setup"])

    def test_daily_credentials(self):
        path=self.root/"fake.json"
        with patch.dict(os.environ,dict(KITE_API_KEY="dummy",KITE_ACCESS_TOKEN_FILE=str(path))):
            path.write_text('{"date":"2026-12-28","access_token":"sample"}')
            self.assertEqual(daily_pair(T.astimezone(ZoneInfo("Pacific/Honolulu"))),("dummy","sample"))
            with self.assertRaises(ValueError):
                daily_pair(T+timedelta(days=1))

    @unittest.skipUnless(hasattr(time,"tzset"),"Linux process timezone")
    def test_native_clock(self):
        prior=os.environ.get("TZ")
        try:
            for zone in ZONES:
                os.environ["TZ"]=zone
                time.tzset()
                self.assertEqual(ticker_time(datetime.fromtimestamp(U.timestamp())),U)
                pin_clock()
                self.assertEqual(datetime.fromtimestamp(U.timestamp()),U.replace(tzinfo=None))
        finally:
            if prior is None:os.environ.pop("TZ",None)
            else:os.environ["TZ"]=prior
            time.tzset()

    @unittest.skipUnless(os.name=="posix","Linux lock")
    def test_lock(self):
        with patch.dict(os.environ,dict(V3_STATE_DIR=str(self.root))):
            with singleton("engine"):
                with self.assertRaises(SystemExit):
                    with singleton("engine"):pass
