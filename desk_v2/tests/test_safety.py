"""All fixture prices here are synthetic stress-test inputs, NOT trading performance."""
import copy, datetime as dt, tempfile, time, unittest, sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from market import Bar,validate,kraken
from engine import CFG,new_state,proposal,pilot,shield,mark_position,refresh_risk,Ledger,day_at
from coordinator import gate
NOW=1800000000
STEP=3600
T=NOW//STEP*STEP-STEP
class Safety(unittest.TestCase):
    def setUp(self):
        self.c=copy.deepcopy(CFG);self.s=new_state(NOW,self.c)
        self.p=proposal("XBTEUR",Bar(T,100,101,99,100,1000),("breakout",.025,.05),self.c)
        self.s["snapshots"]["XBTEUR"]={"bar_t":T}
    def enter(self,frac=1):
        return pilot(self.s,self.p,NOW,self.c,self.p['id'],True,frac)
    def test_no_live_or_gate_override(self):
        self.assertFalse(gate());self.assertIn("validatie",pilot(self.s,self.p,NOW,self.c,self.p['id'],gate()))
        self.assertEqual(self.s["cash"],250)
    def test_no_permission(self):
        self.assertEqual(pilot(self.s,self.p,NOW,self.c,"wrong",True),"no explicit approval")
        self.assertFalse(self.s["positions"])
    def test_duplicate_order(self):
        self.enter();cash=self.s["cash"];self.assertIn("duplicate",self.enter());self.assertEqual(cash,self.s["cash"])
    def test_flash_crash_gap_stop(self):
        self.enter();p=self.s["positions"]["XBTEUR"];# latest candle after hypothetical entry
        b1=Bar(T+STEP,100,101,99,100,1);b2=Bar(T+2*STEP,70,75,60,65,1)
        events=mark_position(self.s,"XBTEUR",[b1,b2],T+3*STEP,self.c)
        self.assertEqual(events[0]["kind"],"PAPER_EXIT");self.assertLess(events[0]["pnl_eur"],-1.25)
        self.assertTrue(self.s["day_halt"]);self.assertFalse(self.s["positions"])
    def test_missed_stop(self):
        self.enter();b=Bar(T+2*STEP,90,95,80,85,1)
        result=mark_position(self.s,"XBTEUR",[b],T+3*STEP,self.c)
        self.assertTrue(self.s["user_halt"]);self.assertIn("missing",result[0]["reason"])
        self.assertTrue(self.s["positions"]["XBTEUR"]["stale"])
    def test_stale_price(self):
        self.assertIn("stale",shield(self.s,self.p,NOW+10800,self.c,True)[1])
    def test_api_timeout(self):
        with patch("market.read",side_effect=TimeoutError("fixture timeout")):
            with self.assertRaises(TimeoutError):kraken("XBTEUR",60,NOW)
        self.s["errors"]["XBTEUR"]="timeout"
        self.assertEqual(shield(self.s,self.p,NOW,self.c,True)[0],0)
    def test_timezone_dst(self):
        before=dt.datetime(2026,3,28,22,59,tzinfo=dt.timezone.utc).timestamp()
        after=dt.datetime(2026,3,28,23,1,tzinfo=dt.timezone.utc).timestamp()
        self.assertEqual(day_at(before),"2026-03-28");self.assertEqual(day_at(after),"2026-03-29")
        self.assertEqual(day_at(dt.datetime(2026,10,25,1,30,tzinfo=dt.timezone.utc).timestamp()),"2026-10-25")
    def test_partial_fill(self):
        qty,_=shield(self.s,self.p,NOW,self.c,True);result=self.enter(.4)
        self.assertIn("partial",result);self.assertAlmostEqual(self.s["positions"]["XBTEUR"]["qty"],qty*.4)
        self.assertTrue(self.s["user_halt"]);self.assertEqual(shield(self.s,self.p,NOW,self.c,True)[0],0)
    def test_daily_and_permanent_drawdown(self):
        self.s["cash"]=242.49;refresh_risk(self.s,NOW,self.c);self.assertTrue(self.s["day_halt"])
        self.s["cash"]=212.49;refresh_risk(self.s,NOW,self.c);self.assertTrue(self.s["hard_halt"])
        refresh_risk(self.s,NOW+86400,self.c);self.assertTrue(self.s["hard_halt"])
    def test_risk_size_includes_costs(self):
        self.enter();p=self.s["positions"]["XBTEUR"];self.assertLessEqual(p["risk"],1.250000001);self.assertGreaterEqual(self.s["cash"],0)
    def test_restart_atomic_ledger(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"ledger.sqlite"
            l=Ledger(path);l.change(lambda s:(s.update(user_halt=True) or [{"kind":"HALT"}]))
            resumed=Ledger(path);self.assertTrue(resumed.get()["user_halt"]);self.assertEqual(resumed.recent()[0]["kind"],"HALT")
    def test_failure_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            l=Ledger(Path(d)/"ledger.sqlite")
            def fail(s):
                s["cash"]=0;raise RuntimeError("fixture crash")
            with self.assertRaises(RuntimeError):l.change(fail)
            self.assertEqual(l.get()["cash"],250)
    def test_candle_validation(self):
        bars=[Bar(i*STEP,100,102,98,101,10) for i in range(45)]
        validate(bars,STEP)
        with self.assertRaises(ValueError):validate(bars[:20]+bars[21:],STEP)
if __name__=="__main__":unittest.main()
