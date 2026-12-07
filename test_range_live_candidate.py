import copy, unittest
from unittest.mock import patch, Mock
import range_live_candidate as m
import range_lab as e
class Stub:
    base=m.PUBLIC
    def __init__(self):
        self.b=e.fixture();self.calls=[]
    def request(self,label,url,body=None):
        self.calls.append((label,url,body))
        return {"top_pools":{"data":[{"attributes":{"address":self.b["pool"]}}]},"pool_metadata":self.b["pool_metadata"],"hourly_ohlcv":self.b["ohlcv"],"solana_getAccountInfo":self.b["rpc"]}[label]
class Tests(unittest.TestCase):
    def test_public_rejects_key(self):
        with self.assertRaises(ValueError):m.Transport("public","TEST_ONLY")
    def test_pro_requires_key(self):
        with self.assertRaises(ValueError):m.Transport("authorized_pro")
    def test_invalid_provider(self):
        with self.assertRaises(ValueError):m.Transport("other")
    def test_reject_unknown_endpoint(self):
        t=m.Transport("public")
        with self.assertRaises(ValueError):t.request("other","https://example.invalid")
        self.assertEqual(t.records,[])
    def test_reject_wrong_market_origin(self):
        t=m.Transport("public")
        with self.assertRaises(ValueError):t.request("pool_metadata","https://example.invalid")
        self.assertEqual(t.records,[])
    def test_reject_non_readonly_rpc(self):
        t=m.Transport("public")
        with self.assertRaises(ValueError):t.request("solana_getAccountInfo",m.RPC,{"method":"sendTransaction"})
        self.assertEqual(t.records,[])
    def test_reject_market_post(self):
        t=m.Transport("public")
        with self.assertRaises(ValueError):t.request("pool_metadata",m.PUBLIC+"pools",{"x":1})
    def test_redirect_rejected(self):
        with self.assertRaises(ValueError):m.RejectRedirect().redirect_request()
    def test_request_budget(self):
        t=m.Transport("public");t.records=[{}]*4
        with self.assertRaises(ValueError):t.request("top_pools",m.PUBLIC+"pools")
    def test_four_step_pipeline(self):
        s=Stub(); report,ev=m.analyze(s,asof=s.b["as_of"])
        self.assertEqual([x[0] for x in s.calls],["top_pools","pool_metadata","hourly_ohlcv","solana_getAccountInfo"])
        self.assertEqual(report["mode"],"imported_unverified")
        self.assertEqual(report["series"][0]["lp_value"],"10000.00000000")
        self.assertEqual(report["series"][0]["hold_value"],"10000.00000000")
    def test_explicit_pool_has_three_requests(self):
        s=Stub();m.analyze(s,pool=s.b["pool"],asof=s.b["as_of"]);self.assertEqual(len(s.calls),3)
    def test_invalid_pool_rejected(self):
        s=Stub()
        with self.assertRaises(ValueError):m.analyze(s,pool="invalid",asof=s.b["as_of"])
        self.assertEqual(s.calls,[])
    def test_metadata_mismatch(self):
        s=Stub();s.b["pool_metadata"]["data"]["id"]="wrong"
        with self.assertRaises(ValueError):m.analyze(s,asof=s.b["as_of"])
    def test_pro_key_not_sent_to_rpc(self):
        t=m.Transport("authorized_pro","TEST_ONLY")
        r=Mock();r.__enter__=Mock(return_value=r);r.__exit__=Mock(return_value=False);r.status=200;r.read.return_value=b'{}'
        with patch.object(m,"build_opener") as op:
            op.return_value.open.return_value=r
            t.request("solana_getAccountInfo",m.RPC,{"method":"getAccountInfo"})
            request=op.return_value.open.call_args.args[0]
            self.assertNotIn("TEST_ONLY",str(request.header_items()))
    def test_public_no_secret_header(self):
        t=m.Transport("public")
        r=Mock();r.__enter__=Mock(return_value=r);r.__exit__=Mock(return_value=False);r.status=200;r.read.return_value=b'{}'
        with patch.object(m,"build_opener") as op:
            op.return_value.open.return_value=r
            t.request("top_pools",m.PUBLIC+"pools?page=1")
            request=op.return_value.open.call_args.args[0]
            self.assertNotIn("x-cg-pro-api-key",str(request.header_items()).lower())
if __name__=="__main__":unittest.main()
