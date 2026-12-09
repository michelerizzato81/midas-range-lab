"""No real network, credentials, wallets or transactions."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from decimal import Decimal as D
import range_surface_run as r
import range_lab as e

class FakeClient:
    mode="live"
    def __init__(self,b):
        self.b=b;self.status_calls=0;self.market_calls=[]
        self.status={"mode":"live","counts":{"range-lab":{}},"paused_until":0}
    def request(self,payload):
        assert payload=={"status":True}
        self.status_calls+=1
        return {"status":self.status}
    def range_market(self,pool,now):
        self.market_calls.append((pool,now))
        return {"mode":self.mode,"pool_metadata":self.b["pool_metadata"],"ohlcv":self.b["ohlcv"]}

def fixture27():
    b=e.fixture()
    start=min(x[0] for x in b["ohlcv"]["data"]["attributes"]["ohlcv_list"])
    prices=[D("0.0137219")+D(i%7)*D("0.0007183")-D(i//7)*D("0.0002319") for i in range(27)]
    candles=[]
    for i,c in enumerate(prices):
        o=prices[i-1] if i else c
        candles.append([start+3600*i,str(o),str(max(c,o)*D("1.12")),str(min(c,o)*D("0.88")),str(c),"100"])
    b["ohlcv"]["data"]["attributes"]["ohlcv_list"]=candles[::-1]
    b["as_of"]=start+len(candles)*3600
    return b

class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.b=fixture27();self.client=FakeClient(self.b);self.rpc_calls=[]
    def clock(self):return self.b["as_of"]
    def rpc(self,url,body):
        self.rpc_calls.append((url,body));return self.b["rpc"]
    def collect(self,**kw):
        return r.collect(self.client,self.b["pool"],clock=self.clock,rpc=self.rpc,**kw)
    def test_injected_single_acquisition_27_candles(self):
        x=self.collect()
        self.assertEqual(self.client.status_calls,1)
        self.assertEqual(self.client.market_calls,[(self.b["pool"],self.b["as_of"])])
        self.assertEqual(self.rpc_calls,[(e.RPC,e.request_specs(self.b["pool"],self.b["as_of"])["rpc"]["body"])])
        self.assertEqual(x["mode"],"imported_unverified")
        s,_=r.analyze(x)
        self.assertEqual(s["complete_candles"],27)
        self.assertEqual(s["calibration_closes"],18)
        self.assertEqual(s["holdout_later_closes"],9)
        self.assertEqual(s["candidate_evaluations_including_holdout"],400)
        self.assertEqual(s["oracle_checks_passed"],4108)
    def test_demo(self):
        s,_=r.analyze(e.normalize_bundle(e.fixture()))
        self.assertTrue(s["all_checks_passed"]);self.assertEqual(s["mode"],"synthetic")
    def test_cutoff_before_status(self):
        with self.assertRaises(ValueError):
            r.collect(self.client,self.b["pool"],clock=lambda:r.adapter.g.CUTOFF,rpc=self.rpc)
        self.assertEqual(self.client.status_calls,0)
    def test_paused_gateway(self):
        self.client.status["paused_until"]=self.clock()+1
        with self.assertRaises(ValueError):self.collect()
        self.assertEqual(self.client.market_calls,[])
        self.assertEqual(self.rpc_calls,[])
    def test_synthetic_gateway(self):
        self.client.mode="synthetic"
        with self.assertRaises(ValueError):self.collect()
        self.assertEqual(self.client.status_calls,0)
    def test_wrong_pool(self):
        with self.assertRaises(ValueError):r.collect(self.client,"invalid",clock=self.clock,rpc=self.rpc)
        self.assertEqual(self.client.status_calls,0)
    def test_provider_failure_no_retry(self):
        with patch.object(self.client,"range_market",side_effect=OSError("injected")) as call:
            with self.assertRaises(OSError):self.collect()
            self.assertEqual(call.call_count,1)
        self.assertEqual(self.rpc_calls,[])
    def test_cutoff_after_market_before_rpc(self):
        times=iter([self.clock(),self.clock(),r.adapter.g.CUTOFF])
        with self.assertRaises(ValueError):r.collect(self.client,self.b["pool"],clock=lambda:next(times),rpc=self.rpc)
        self.assertEqual(len(self.client.market_calls),1)
        self.assertEqual(self.rpc_calls,[])
    def test_rpc_malformed_id(self):
        reply=copy.deepcopy(self.b["rpc"]);reply["id"]=True
        with self.assertRaises(ValueError):
            r.collect(self.client,self.b["pool"],clock=self.clock,rpc=lambda *a:reply)
    def test_gap_rejected(self):
        self.b["ohlcv"]["data"]["attributes"]["ohlcv_list"].pop(5)
        with self.assertRaises(ValueError):self.collect()
    def test_pair_orientation_rejected(self):
        self.b["ohlcv"]["meta"]["base"]["address"]=self.b["quote_mint"]
        with self.assertRaises(ValueError):self.collect()
    def test_too_few_closes(self):
        b=copy.deepcopy(self.b);b["ohlcv"]["data"]["attributes"]["ohlcv_list"]=b["ohlcv"]["data"]["attributes"]["ohlcv_list"][:4]
        with self.assertRaises(ValueError):r.analyze(e.normalize_bundle(b))
    def test_import_never_relabels_synthetic(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bundle.json";p.write_text(json.dumps(self.b))
            self.assertEqual(r.load(p)["mode"],"imported_unverified")
    def test_duplicate_json_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bundle.json";p.write_text('{"mode":"synthetic","mode":"synthetic"}')
            with self.assertRaises(ValueError):r.load(p)
    def test_oracle_detects_altered_metric(self):
        original=r.offset.report
        def tampered(x,c):
            result=original(x,c)
            result["analysis"]["training_grid"][0]["terminal_lp_value_quote"]="0"
            return result
        with patch.object(r.offset,"report",side_effect=tampered):
            with self.assertRaisesRegex(ValueError,"Independent numeric mismatch"):
                r.analyze(e.normalize_bundle(e.fixture()))

if __name__=="__main__":unittest.main()
