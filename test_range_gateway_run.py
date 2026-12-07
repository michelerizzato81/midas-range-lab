import unittest
from decimal import Decimal as D
import range_gateway_run as adapter
import range_lab as engine
class Client:
 mode='live'
 def __init__(self,bundle):self.bundle=bundle;self.calls=[]
 def range_market(self,pool,asof):
  self.calls.append((pool,asof));return {'mode':self.mode,'pool_metadata':self.bundle['pool_metadata'],'ohlcv':self.bundle['ohlcv']}
class Tests(unittest.TestCase):
 def test_equal_benchmark_and_fixed_rpc(self):
  b=engine.fixture()
  c=Client(b)
  calls=[]
  def rpc(url,body):calls.append((url,body));return b['rpc']
  r,e=adapter.analyze(c,b['pool'],asof=b['as_of'],rpc=rpc)
  self.assertEqual(D(r['series'][0]['lp_value']),D(10000))
  self.assertEqual(D(r['series'][0]['hold_value']),D(10000))
  self.assertEqual(e['mode'],'imported_unverified')
  self.assertEqual(calls,[(engine.request_specs(b['pool'],b['as_of'])['rpc']['url'],engine.request_specs(b['pool'],b['as_of'])['rpc']['body'])])
 def test_synthetic_gateway_rejected(self):
  b=engine.fixture();c=Client(b);c.mode='synthetic'
  with self.assertRaises(ValueError):adapter.analyze(c,b['pool'])
 def test_bad_pool_before_network(self):
  c=Client(engine.fixture())
  with self.assertRaises(ValueError):adapter.analyze(c,'https://invalid')
  self.assertEqual(c.calls,[])
