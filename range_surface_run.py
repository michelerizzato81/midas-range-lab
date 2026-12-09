#!/usr/bin/env python3
"""One-shot private v0.3 review with an independent piecewise value oracle.

Synthetic demo by default only when explicitly selected. Imported bundles
remain unverified. Live acquisition requires an already running approved
private gateway with its existing cumulative ledger; no key handling or retries.
"""
import argparse
import json
import os
from decimal import Decimal as D, localcontext
from pathlib import Path
import time
import range_lab as engine
import risk_surface as offset
import exposure_surface as exposure
import range_gateway_run as adapter

TOL=D("0.0000000101")
MAX_INPUT=4_000_000

def clock_before_cutoff(clock):
    now=int(clock())
    if not 3600<=now<adapter.g.CUTOFF:
        raise ValueError("Local cutoff or invalid clock")
    return now

def collect(client,pool,*,clock=time.time,rpc=adapter.rpc_fetch):
    pool=engine.pubkey(pool)
    now=clock_before_cutoff(clock)
    if client.mode!="live":raise ValueError("Approved live gateway required")
    status=client.request({"status":True})["status"]
    if status["mode"]!="live" or "range-lab" not in status["counts"] or status.get("paused_until",0)>now:
        raise ValueError("Approved gateway unavailable or paused")
    clock_before_cutoff(clock)
    market=client.range_market(pool,now)
    if market["mode"]!="live":raise ValueError("Unexpected gateway mode")
    rel=market["pool_metadata"]["data"]["relationships"]
    mints=[engine.pubkey(rel[k]["data"]["id"].removeprefix("solana_")) for k in ("base_token","quote_token")]
    spec=engine.request_specs(pool,now)["rpc"]
    clock_before_cutoff(clock)
    reply=rpc(spec["url"],spec["body"])
    clock_before_cutoff(clock)
    if type(reply.get("id")) is not int or reply["id"]!=1 or reply.get("jsonrpc","2.0")!="2.0":
        raise ValueError("Invalid RPC envelope")
    return engine.normalize_bundle({"mode":"imported_unverified","as_of":now,"pool":pool,
        "base_mint":mints[0],"quote_mint":mints[1],"ohlcv":market["ohlcv"],
        "pool_metadata":market["pool_metadata"],"rpc":reply})

def load(path):
    with Path(path).open("rb") as f:raw=f.read(MAX_INPUT+1)
    if not raw or len(raw)>MAX_INPUT:raise ValueError("Invalid input size")
    b=adapter.g.loads(raw.decode("utf-8"))
    if not isinstance(b,dict):raise ValueError("Expected bundle")
    b["mode"]="imported_unverified"
    return engine.normalize_bundle(b)

def oracle(rows,capital,lower,upper):
    """Independent value formula; compare using exact input bounds, not
    the simulator's rounded display prices or its inventory loop."""
    with localcontext() as ctx:
        ctx.prec=100
        C=D(capital); a=D(lower); b=D(upper); p0=rows[0][4]
        sa,sb,s0=a.sqrt(),b.sqrt(),p0.sqrt()
        denom=2*s0-p0/sb-sa
        L=C/denom
        x0=L*(1/s0-1/sb);y0=L*(s0-sa)
        peak=C;dd=D(0);short=D(0);outside=0;touch=0
        for i,(_,o,h,l,p,v) in enumerate(rows):
            if p<=a:lp=L*p*(1/sa-1/sb)
            elif p>=b:lp=L*(sb-sa)
            else:lp=L*(2*p.sqrt()-p/sb-sa)
            hold=x0*p+y0
            gap=max(D(0),hold-lp)
            peak=max(peak,lp)
            dd=max(dd,100*(peak-lp)/peak)
            short=max(short,100*gap/hold)
            if i:
                outside+=int(p<=a or p>=b)
                touch+=int(l<=a or h>=b)
        return {"initial_base_units":x0,"initial_quote_units":y0,
                "actual_base_weight_pct":100*x0*p0/C,
                "initial_base_weight_pct":100*x0*p0/C,
                "entry_liquidity_efficiency":2*L*s0/C,
                "max_close_drawdown_pct":dd,"max_relative_shortfall_pct":short,
                "terminal_fee_hurdle_quote":gap,"terminal_lp_value_quote":lp,
                "terminal_hold_value_quote":hold,
                "outside_or_boundary_closes":outside,"boundary_touch_intervals":touch,
                "intervals":len(rows)-1}

def analyze(e,capital="10000"):
    capital=engine.number(capital)
    if len(e["rows"])<5:raise ValueError("Need five completed closes")
    a=offset.report(e,capital)
    b=exposure.compare(e,capital)
    train=e["rows"][:b["calibration_closes"]]
    test=e["rows"][b["calibration_closes"]-1:]
    cases=[]
    cases.extend((train,r) for r in a["analysis"]["training_grid"])
    cases.extend((test,r["holdout"]) for r in a["analysis"]["predeclared_holdout_replays"])
    for group in b["groups"]:
        cases.extend((train,r) for r in group["calibration"])
        cases.append((test,group["holdout_same_rule"]))
    count=0; maximum=D(0)
    with localcontext() as ctx:
        ctx.prec=100
        for rows,r in cases:
            expected=oracle(rows,capital,r["lower"],r["upper"])
            for k,v in expected.items():
                if k not in r:continue
                if isinstance(v,int):
                    if r[k]!=v:raise ValueError("Independent count mismatch: "+k)
                else:
                    err=abs(D(r[k])-v)
                    maximum=max(maximum,err)
                    if err>TOL:raise ValueError("Independent numeric mismatch: "+k)
                count+=1
    summary={"mode":e["mode"],"complete_candles":len(e["rows"]),
             "calibration_closes":len(train),"holdout_later_closes":len(test)-1,
             "offset_candidates":a["candidate_count"],"exposure_candidates":b["candidate_count"],
             "candidate_evaluations_including_holdout":len(cases),
             "oracle_checks_passed":count,"maximum_absolute_report_metric_error":str(maximum),
             "absolute_tolerance":str(TOL),"all_checks_passed":True,
             "scope":"Hypothetical fixed continuous CL; new entry at holdout anchor. No price forecast, fees, trading or actual DEX position reconstruction. Imported evidence is unverified."}
    return summary,{"summary":summary,"offset_surface":a,"exposure_surface":b}

def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo",action="store_true")
    source.add_argument("--input",type=Path)
    source.add_argument("--gateway-socket",type=Path)
    parser.add_argument("--pool")
    parser.add_argument("--capital",default="10000")
    parser.add_argument("--private-output",type=Path,help="New local private report; never overwrites")
    args=parser.parse_args()
    capital=engine.number(args.capital)
    if args.gateway_socket:
        if not args.pool or not args.private_output:parser.error("Supply exact pool and new private output")
        engine.pubkey(args.pool)
        if args.private_output.exists() or args.private_output.is_symlink():parser.error("Output already exists")
        if not args.private_output.parent.is_dir() or args.private_output.parent.stat().st_mode&0o077:
            parser.error("Use an existing private output directory (0700)")
        e=collect(adapter.Client(args.gateway_socket,mode="live"),args.pool)
        access="authenticated_private_gateway_path"
    elif args.input:
        if args.pool or not args.private_output:parser.error("Imported bundles require new private output; no pool option")
        if not args.private_output.parent.is_dir() or args.private_output.parent.stat().st_mode&0o077:
            parser.error("Use an existing private output directory (0700)")
        e=load(args.input);access="imported_unverified"
    else:
        if args.pool:parser.error("No pool option in demo")
        e=engine.normalize_bundle(engine.fixture());access="synthetic_only"
    summary,report=analyze(e,capital)
    summary["provider_access"]=access
    if args.private_output:
        fd=os.open(args.private_output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"w") as f:json.dump(report,f,indent=2);f.write("\n")
    print(json.dumps(summary,indent=2))
if __name__=="__main__":
    try:main()
    except Exception as exc:raise SystemExit("Stopped safely ("+type(exc).__name__+")")
