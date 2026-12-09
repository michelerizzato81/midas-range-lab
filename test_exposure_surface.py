import unittest
from decimal import Decimal as D
from range_lab import fixture,normalize_bundle
from exposure_surface import design_range,evaluate,compare
from risk_surface import objective,dominates

class ExposureTests(unittest.TestCase):
    def setUp(self):
        self.e=normalize_bundle(fixture())
    def test_target_weight_and_efficiency(self):
        for w in (10,30,50,70,90):
            for eff in (2,5,20,100):
                r=evaluate(self.e,"10000",w,eff)
                self.assertEqual(D(r["actual_base_weight_pct"]),D(w))
                self.assertEqual(D(r["entry_liquidity_efficiency"]),D(eff))
    def test_symmetric_log_bounds(self):
        lo,hi=design_range(D(100),50,4)
        self.assertAlmostEqual(float(lo*hi),10000.0,places=9)
    def test_initial_passive_holdings_identical(self):
        for w in (10,50,90):
            rs=[evaluate(self.e,"10000",w,eff) for eff in (2,5,20,100)]
            self.assertEqual(len({(r["initial_base_units"],r["initial_quote_units"]) for r in rs}),1)
            self.assertEqual(len({r["terminal_hold_value_quote"] for r in rs}),1)
    def test_price_scaling(self):
        a,b=design_range(D(100),30,10)
        c,d=design_range(D(1000),30,10)
        self.assertAlmostEqual(float(c/a),10.0,places=12)
        self.assertAlmostEqual(float(d/b),10.0,places=12)
    def test_invalid_weights_and_efficiencies(self):
        for w,e in ((0,2),(100,2),(True,2),(50,1),(90,1),(50,0),(50,"NaN")):
            with self.assertRaises((ValueError,TypeError)):
                design_range(D(100),w,e)
    def test_default_grid(self):
        result=compare(self.e)
        self.assertEqual(result["candidate_count"],99)
        self.assertEqual(len(result["groups"]),9)
        self.assertEqual(result["mode"],"synthetic")
    def test_frontiers_within_fixed_exposure(self):
        for g in compare(self.e,weights=(30,50,70),efficiencies=(2,5,20))["groups"]:
            rows=g["calibration"]
            self.assertTrue(all(r["target_base_weight_pct"]==g["target_base_weight_pct"] for r in rows))
            for r in rows:
                is_pareto=r["target_efficiency"] in g["pareto_efficiencies"]
                self.assertEqual(is_pareto,not any(dominates(objective(other),objective(r)) for other in rows))
    def test_no_holdout_leakage(self):
        a=compare(self.e,split=12,weights=(30,50,70),efficiencies=(2,5,20))
        other={**self.e,"rows":list(self.e["rows"])}
        for i in range(12,len(other["rows"])):
            t,o,h,l,p,v=other["rows"][i]
            other["rows"][i]=(t,D(150),D(152),D(148),D(150),v)
        b=compare(other,split=12,weights=(30,50,70),efficiencies=(2,5,20))
        for x,y in zip(a["groups"],b["groups"]):
            self.assertEqual(x["calibration"],y["calibration"])
            self.assertEqual(x["predeclared_low_shortfall_training"],y["predeclared_low_shortfall_training"])
            self.assertNotEqual(x["holdout_same_rule"],y["holdout_same_rule"])
    def test_holdout_reanchors_with_same_parameters(self):
        for g in compare(self.e,split=12,weights=(50,),efficiencies=(2,5,20))["groups"]:
            a=g["predeclared_low_shortfall_training"]; b=g["holdout_same_rule"]
            self.assertEqual(a["target_base_weight_pct"],b["target_base_weight_pct"])
            self.assertEqual(a["target_efficiency"],b["target_efficiency"])
            self.assertEqual(D(b["entry_price"]),self.e["rows"][11][4])
    def test_invalid_grids(self):
        for w,e in (((),(2,)),((50,50),(2,)),((50,),(2,2)),((50,),())):
            with self.assertRaises(ValueError):
                compare(self.e,weights=w,efficiencies=e)

if __name__=="__main__":
    unittest.main()
