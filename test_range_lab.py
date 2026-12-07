import copy, unittest
from decimal import Decimal as D, localcontext
import range_lab as r
class Tests(unittest.TestCase):
    def setUp(self):
        self.b=r.fixture();self.e=r.normalize_bundle(self.b)
    def report(self,lo="90",hi="110"):return r.simulate(self.e,"10000",lo,hi)
    def test_entry_mark(self):
        x=self.report()["series"][0];self.assertEqual(D(x["lp_value"]),D(10000));self.assertEqual(D(x["hold_value"]),D(10000))
    def test_unchanged_price(self):
        a,b=r.units(D(100),D(90),D(110))
        with localcontext() as ctx:
            ctx.prec=50
            self.assertGreater(a*100+b,D(0))
    def test_bounds(self):
        self.assertEqual(r.units(D(89),D(90),D(110))[1],0)
        self.assertEqual(r.units(D(111),D(90),D(110))[0],0)
    def test_monotonic_shortfall_nonnegative(self):
        for x in self.report()["series"]:self.assertGreaterEqual(D(x["fee_hurdle_quote"]),0);self.assertLessEqual(D(x["lp_value"]),D(x["hold_value"])+D(".00000001"))
    def test_boundary_counts(self):
        x=self.report();self.assertEqual(x["intervals_after_entry"],17);self.assertGreater(x["intervals_touching_or_crossing_boundary"],x["outside_or_boundary_closes"])
    def test_final_is_series_end(self):self.assertEqual(self.report()["final"],self.report()["series"][-1])
    def test_drawdown_bounds(self):self.assertTrue(0<=D(self.report()["max_close_drawdown_pct"])<=100)
    def test_wide_reduces_final_shortfall_in_fixture(self):
        a,b=self.report(),self.report("50","150");self.assertGreater(D(a["final"]["fee_hurdle_quote"]),D(b["final"]["fee_hurdle_quote"]))
    def test_bad_range(self):
        for lo,hi in [("100","120"),("80","100"),("120","90"),("0","110")]:
            with self.assertRaises(ValueError):self.report(lo,hi)
    def test_bad_capital(self):
        with self.assertRaises(ValueError):r.simulate(self.e,"0","90","110")
    def test_duplicate(self):
        x=self.b["ohlcv"]["data"]["attributes"]["ohlcv_list"];x[1][0]=x[0][0]
        with self.assertRaises(ValueError):r.normalize_bundle(self.b)
    def test_gap(self):
        self.b["ohlcv"]["data"]["attributes"]["ohlcv_list"].pop(3)
        with self.assertRaises(ValueError):r.normalize_bundle(self.b)
    def test_unclosed(self):
        self.b["as_of"]-=1
        with self.assertRaises(ValueError):r.normalize_bundle(self.b)
    def test_bad_ohlc(self):
        self.b["ohlcv"]["data"]["attributes"]["ohlcv_list"][0][2]="0.1"
        with self.assertRaises(ValueError):r.normalize_bundle(self.b)
    def test_bad_volume(self):
        self.b["ohlcv"]["data"]["attributes"]["ohlcv_list"][0][5]="-1"
        with self.assertRaises(ValueError):r.normalize_bundle(self.b)
    def test_zero_volume_allowed(self):
        self.b["ohlcv"]["data"]["attributes"]["ohlcv_list"][0][5]="0"
        self.assertEqual(r.normalize_bundle(self.b)["rows"][-1][-1],0)
    def test_pair_mismatch(self):
        self.b["ohlcv"]["meta"]["base"]["address"]=self.b["quote_mint"]
        with self.assertRaises(ValueError):r.normalize_bundle(self.b)
    def test_wrong_pool(self):
        self.b["pool_metadata"]["data"]["attributes"]["address"]=self.b["base_mint"]
        with self.assertRaises(ValueError):r.normalize_bundle(self.b)
    def test_pool_missing(self):
        self.b["rpc"]["result"]["value"]=None
        with self.assertRaises(ValueError):r.normalize_bundle(self.b)
    def test_executable_rejected(self):
        self.b["rpc"]["result"]["value"]["executable"]=True
        with self.assertRaises(ValueError):r.normalize_bundle(self.b)
    def test_rpc_error(self):
        self.b["rpc"]["error"]={}
        with self.assertRaises(ValueError):r.normalize_bundle(self.b)
    def test_modes(self):
        self.b["mode"]="live"
        with self.assertRaises(ValueError):r.normalize_bundle(self.b)
    def test_import_mode_preserved(self):
        self.b["mode"]="imported_unverified"
        self.assertEqual(r.simulate(r.normalize_bundle(self.b),"10000","90","110")["mode"],"imported_unverified")
    def test_invalid_decimal(self):
        for x in [True,None,"NaN","Infinity","-1",0.5,"1e-99"]:
            with self.assertRaises(ValueError):r.number(x)
    def test_specs(self):
        x=r.request_specs(self.b["pool"],self.b["as_of"])
        self.assertIn("currency=token",x["ohlcv"]["url"]);self.assertIn("include_empty_intervals=true",x["ohlcv"]["url"])
        self.assertEqual(x["rpc"]["body"]["method"],"getAccountInfo")
        self.assertEqual(x["rpc"]["body"]["params"][1]["commitment"],"finalized")
        self.assertIn("before_timestamp="+str(self.b["as_of"]-1),x["ohlcv"]["url"])
    def test_specs_reject_url(self):
        with self.assertRaises(ValueError):r.request_specs("https://x",self.b["as_of"])
    def test_deterministic(self):self.assertEqual(r.demo(),r.demo())
    def test_all_demo_synthetic(self):self.assertTrue(all(x["mode"]=="synthetic" for x in r.demo()["scenarios"]))
if __name__=="__main__":unittest.main()
