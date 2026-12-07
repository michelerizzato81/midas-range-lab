#!/usr/bin/env python3
"""Lab-only, read-only transport for the unmodified RangeLab engine."""
import argparse, datetime as dt, hashlib, json, os, pathlib, time
from decimal import Decimal as D
from urllib.parse import urlparse
from urllib.request import Request, build_opener, HTTPRedirectHandler
import range_lab as engine
ROOT=pathlib.Path(__file__).resolve().parent
PUBLIC="https://api.geckoterminal.com/api/v2/networks/solana/"
PRO="https://pro-api.coingecko.com/api/v3/onchain/networks/solana/"
RPC=engine.RPC
class RejectRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("Redirect rejected")
class Transport:
    def __init__(self,provider,key=None):
        if provider not in ("public","authorized_pro"):raise ValueError("Invalid provider")
        if provider=="authorized_pro" and not key:raise ValueError("Project-authorized credential required")
        if provider=="public" and key:raise ValueError("Public mode must not receive a key")
        self.base=PUBLIC if provider=="public" else PRO
        self.provider=provider
        self._key=key
        self.records=[]
    def request(self,label,url,body=None):
        if len(self.records)>=4:raise ValueError("Request budget exhausted")
        expected={"top_pools","pool_metadata","hourly_ohlcv","solana_getAccountInfo"}
        if label not in expected or any(r["endpoint"]==label for r in self.records):raise ValueError("Invalid or repeated endpoint")
        if label=="solana_getAccountInfo":
            if url!=RPC or not isinstance(body,dict) or body.get("method")!="getAccountInfo":raise ValueError("Only fixed read-only RPC allowed")
        else:
            if not url.startswith(self.base+"pools") or body is not None:raise ValueError("Unexpected market-data route")
            u=urlparse(url)
            if u.scheme!="https" or u.hostname!=urlparse(self.base).hostname or u.username or u.password or u.fragment:raise ValueError("Unexpected provider origin")
        headers={"Accept":"application/json","Content-Type":"application/json","User-Agent":"MIDAS-RangeLab-local-candidate/0.1"}
        if label!="solana_getAccountInfo":
            if self.provider=="authorized_pro":headers["x-cg-pro-api-key"]=self._key
            else:headers["Accept"]="application/json;version=20230203"
        record={"endpoint":label,"http":None}
        self.records.append(record)
        req=Request(url,data=json.dumps(body).encode() if body is not None else None,headers=headers)
        with build_opener(RejectRedirect()).open(req,timeout=18) as res:
            record["http"]=res.status
            raw=res.read(4000001)
            if len(raw)>4000000:raise ValueError("Oversized response")
            record["response_sha256"]=hashlib.sha256(raw).hexdigest()
            return json.loads(raw,parse_float=D)
def collect(transport,pool=None,asof=None):
    if pool is None:
        sample=transport.request("top_pools",transport.base+"pools?page=1")
        pool=engine.pubkey(sample["data"][0]["attributes"]["address"])
    else:pool=engine.pubkey(pool)
    asof=int(time.time()) if asof is None else asof
    spec=engine.request_specs(pool,asof)
    meta=transport.request("pool_metadata",spec["pool"]["url"].replace(engine.CG,transport.base+"pools/",1))
    rel=meta["data"]["relationships"]
    mints=[engine.pubkey(rel[k]["data"]["id"].removeprefix("solana_")) for k in ("base_token","quote_token")]
    candles=transport.request("hourly_ohlcv",spec["ohlcv"]["url"].replace(engine.CG,transport.base+"pools/",1))
    rpc=transport.request("solana_getAccountInfo",spec["rpc"]["url"],spec["rpc"]["body"])
    return engine.normalize_bundle({"mode":"imported_unverified","as_of":asof,"pool":pool,"base_mint":mints[0],"quote_mint":mints[1],"ohlcv":candles,"pool_metadata":meta,"rpc":rpc})
def analyze(transport,pool=None,capital="10000",lower=None,upper=None,asof=None):
    evidence=collect(transport,pool,asof)
    entry=evidence["rows"][0][4]
    # Explicitly hypothetical default scenario; no recommendation.
    lo=str(entry*D("0.90")) if lower is None else lower
    hi=str(entry*D("1.10")) if upper is None else upper
    if (lower is None)!=(upper is None):raise ValueError("Provide both range bounds")
    report=engine.simulate(evidence,capital,lo,hi)
    return report,evidence
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--provider",choices=["public","authorized_pro"],required=True)
    p.add_argument("--pool")
    p.add_argument("--capital",default="10000")
    p.add_argument("--lower");p.add_argument("--upper")
    p.add_argument("--authorized-project-key",action="store_true",help="Confirm this project is authorized to use its separately configured key")
    p.add_argument("--private-output",type=pathlib.Path,help="Optional local private report; never publish raw market observations without licence review")
    args=p.parse_args()
    if args.provider=="authorized_pro" and not args.authorized_project_key:p.error("Explicit project authorization required")
    if args.provider=="public" and args.authorized_project_key:p.error("Do not use a credential in public mode")
    key=os.environ.get("RANGELAB_AUTHORIZED_COINGECKO_KEY") if args.provider=="authorized_pro" else None
    t=Transport(args.provider,key)
    result={"utc":dt.datetime.now(dt.timezone.utc).isoformat(),"provider":args.provider,"analyst_plan_verified":False,"production_modified":False,"passed":False}
    try:
        report,evidence=analyze(t,args.pool,args.capital,args.lower,args.upper)
        capital=D(args.capital)
        assert D(report["series"][0]["lp_value"])==capital and D(report["series"][0]["hold_value"])==capital
        result.update(passed=True,finalized_slot=evidence["slot"],complete_candles=len(evidence["rows"]),engine_mode=report["mode"],benchmark_equal_at_entry=True,scenario="hypothetical")
        if args.private_output:
            # Create only a new local file; mode 0600. No automatic publication.
            fd=os.open(args.private_output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,"w") as f:json.dump(report,f,indent=2);f.write("\n")
    except Exception as e:result["error_type"]=type(e).__name__
    finally:
        result["requests"]=t.records
        result["authenticated_pro_request_attempted"]=args.provider=="authorized_pro" and bool(t.records)
        output=ROOT/"RANGELAB_LIVE_CANDIDATE_TEST.json"
        output.write_text(json.dumps(result,indent=2)+"\n")
        print(json.dumps(result,indent=2))
    return int(not result["passed"])
if __name__=="__main__":raise SystemExit(main())
