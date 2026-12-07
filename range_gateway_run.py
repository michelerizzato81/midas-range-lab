#!/usr/bin/env python3
"""RangeLab: authenticated market data via an operator-controlled MIDAS gateway.
Read-only finalized Solana RPC; no trading, wallet or private-key operation.
"""
import argparse, datetime as dt, json, os, pathlib, sys, time, urllib.request
from decimal import Decimal as D
import range_lab as engine
ROOT=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"backend"))
import gateway as g
from client import Client

def rpc_fetch(url,body):
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),g.NoRedirect())
    req=urllib.request.Request(url,data=json.dumps(body).encode(),headers={"Content-Type":"application/json","Accept":"application/json","User-Agent":"MIDAS-RangeLab/0.2"},method="POST")
    with opener.open(req,timeout=12) as res:
        if res.status!=200:raise ValueError("RPC rejected request")
        raw=res.read(g.MAX_BODY+1)
    if not raw or len(raw)>g.MAX_BODY:raise ValueError("Invalid RPC body size")
    return g.loads(raw.decode("utf-8"))

def analyze(client,pool,*,capital="10000",lower=None,upper=None,asof=None,rpc=rpc_fetch):
    if client.mode!="live":raise ValueError("Live gateway required")
    pool=engine.pubkey(pool)
    asof=int(time.time()) if asof is None else asof
    spec=engine.request_specs(pool,asof)["rpc"]
    market=client.range_market(pool,asof)
    if market["mode"]!="live":raise ValueError("Gateway mode mismatch")
    rel=market["pool_metadata"]["data"]["relationships"]
    mints=[engine.pubkey(rel[k]["data"]["id"].removeprefix("solana_")) for k in ("base_token","quote_token")]
    response=rpc(spec["url"],spec["body"])
    evidence=engine.normalize_bundle({"mode":"imported_unverified","as_of":asof,"pool":pool,"base_mint":mints[0],"quote_mint":mints[1],"ohlcv":market["ohlcv"],"pool_metadata":market["pool_metadata"],"rpc":response})
    if (lower is None)!=(upper is None):raise ValueError("Both range bounds required")
    entry=evidence["rows"][0][4]
    lo=str(entry*D("0.90")) if lower is None else lower
    hi=str(entry*D("1.10")) if upper is None else upper
    report=engine.simulate(evidence,capital,lo,hi)
    assert D(report["series"][0]["lp_value"])==D(capital)==D(report["series"][0]["hold_value"])
    return report,evidence

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--gateway-socket",required=True)
    p.add_argument("--pool",required=True)
    p.add_argument("--capital",default="10000")
    p.add_argument("--lower");p.add_argument("--upper")
    p.add_argument("--private-output",type=pathlib.Path)
    a=p.parse_args()
    client=Client(a.gateway_socket,mode="live")
    status=client.request({"status":True})["status"]
    if status["mode"]!="live" or "range-lab" not in status["counts"]:raise ValueError("Approved gateway unavailable")
    report,evidence=analyze(client,a.pool,capital=a.capital,lower=a.lower,upper=a.upper)
    if a.private_output:
        fd=os.open(a.private_output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"w") as f:json.dump(report,f,indent=2);f.write("\n")
    print(json.dumps({"passed":True,"mode":"imported_unverified","provider_access":"authenticated_private_gateway","finalized_slot":evidence["slot"],"complete_candles":len(evidence["rows"]),"equal_initial_capital":True,"scenario":"hypothetical","data_attribution":"Data by CoinGecko API"},indent=2))
if __name__=="__main__":
    try:main()
    except Exception as e:raise SystemExit("Stopped safely ("+type(e).__name__+")")
