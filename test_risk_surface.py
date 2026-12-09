import unittest
from decimal import Decimal as D
from range_lab import fixture,normalize_bundle,simulate,units
from risk_surface import bounds,grid,evaluate,report,pareto,dominates,objective,chronological,offsets_checked,representatives

class SurfaceTests(unittest.TestCase):
    def setUp(self):
        self.e=normalize_bundle(fixture())
    def test_grid_size_and_unique(self):
        rows=grid(self.e,"10000",(2,10,60))
        self.assertEqual(len(rows),9)
        self.assertEqual(len({(r["lower_offset_pct"],r["upper_offset_pct"]) for r in rows}),9)
    def test_bounds(self):
        self.assertEqual(bounds(D(100),10,20),(D(90),D(120)))
    def test_original_engine_agreement(self):
        a=evaluate(self.e,"10000",10,10)
        b=simulate(self.e,"10000","90","110")
        self.assertEqual(a["max_close_drawdown_pct"],b["max_close_drawdown_pct"])
        self.assertEqual(a["terminal_fee_hurdle_quote"],b["final"]["fee_hurdle_quote"])
        self.assertEqual(D(a["max_relative_shortfall_pct"]),max(D(x["relative_shortfall_pct"]) for x in b["series"]))
    def test_efficiency_reference(self):
        r=evaluate(self.e,"10000",10,20)
        p=D(100); lo=D(90); hi=D(120)
        x,y=units(p,lo,hi)
        expected=2*p.sqrt()/(x*p+y)
        self.assertAlmostEqual(float(r["entry_liquidity_efficiency"]),float(expected),places=7)
    def test_narrow_vs_wide(self):
        a=evaluate(self.e,"10000",2,2); b=evaluate(self.e,"10000",60,60)
        self.assertGreater(D(a["entry_liquidity_efficiency"]),D(b["entry_liquidity_efficiency"]))
        self.assertGreater(D(a["max_relative_shortfall_pct"]),D(b["max_relative_shortfall_pct"]))
    def test_relative_shortfall_nonnegative(self):
        for r in grid(self.e,"10000",(2,10,60)):
            self.assertGreaterEqual(D(r["max_relative_shortfall_pct"]),0)
            self.assertLessEqual(D(r["terminal_lp_value_quote"]),D(r["terminal_hold_value_quote"]))
            self.assertTrue(D(0)<=D(r["initial_base_weight_pct"])<=D(100))
    def test_pareto_no_dominated(self):
        rows=grid(self.e,"10000",(2,10,60))
        front=pareto(rows)
        self.assertTrue(front)
        for r in front:
            self.assertFalse(any(dominates(objective(x),objective(r)) for x in rows))
        for r in rows:
            if r not in front:
                self.assertTrue(any(dominates(objective(x),objective(r)) for x in front))
    def test_dominance_equal_and_tradeoff(self):
        self.assertFalse(dominates((1,2,3),(1,2,3)))
        self.assertTrue(dominates((1,2,3),(1,3,3)))
        self.assertFalse(dominates((1,2,3),(2,1,3)))
    def test_holdout_anchor(self):
        a=chronological(self.e,"10000",(2,10,60),split=12)
        self.assertEqual(a["holdout_later_closes"],6)
        for row in a["predeclared_holdout_replays"]:
            self.assertEqual(D(row["holdout"]["entry_price"]),self.e["rows"][11][4])
    def test_no_holdout_leakage(self):
        a=chronological(self.e,"10000",(2,10,60),split=12)
        other={**self.e,"rows":list(self.e["rows"])}
        for i in range(12,len(other["rows"])):
            t,o,h,l,p,v=other["rows"][i]
            other["rows"][i]=(t,D(150),D(152),D(148),D(150),v)
        b=chronological(other,"10000",(2,10,60),split=12)
        self.assertEqual(a["training_grid"],b["training_grid"])
        self.assertEqual(a["pareto_offsets"],b["pareto_offsets"])
        self.assertEqual([x["training"] for x in a["predeclared_holdout_replays"]],[x["training"] for x in b["predeclared_holdout_replays"]])
        self.assertNotEqual([x["holdout"] for x in a["predeclared_holdout_replays"]],[x["holdout"] for x in b["predeclared_holdout_replays"]])
    def test_invalid_split(self):
        for s in (2,17,18,True):
            with self.assertRaises(ValueError):
                chronological(self.e,"10000",(10,),split=s)
    def test_invalid_offsets(self):
        for seq in ((),(10,10),(0,),(-1,),(96,),(True,),(2.0,)):
            with self.assertRaises(ValueError):
                offsets_checked(seq)
    def test_default_grid(self):
        r=report(self.e)
        self.assertEqual(r["candidate_count"],289)
        self.assertEqual(r["mode"],"synthetic")
        self.assertEqual(len(r["analysis"]["predeclared_holdout_replays"]),3)
    def test_deterministic(self):
        self.assertEqual(report(self.e,offsets=(5,15,40)),report(self.e,offsets=(5,15,40)))

if __name__=="__main__":
    unittest.main()
