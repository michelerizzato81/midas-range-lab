#!/usr/bin/env python3
"""Independent tangent-gap oracle for synthetic concentrated-liquidity scenarios.

Uses exact rational arithmetic for the exposure-controlled geometry. For
arbitrary offset bounds uses Decimal(90) with an independently derived
tangent-gap expression, rather than the engine's inventory-marking loop.
No provider, network, wallet or trading operation.
"""
from fractions import Fraction as F
from decimal import Decimal as D, localcontext
from pathlib import Path
import hashlib, json, random
from range_lab import fixture, normalize_bundle, simulate
import risk_surface as raw
import exposure_surface as controlled

ROOT=Path(__file__).resolve().parent
TOL=D("0.0000000101")
CAPITALS=("10000","1234.56")
SEED=20261209

def dec(x):
    return D(x.numerator)/D(x.denominator) if isinstance(x,F) else D(x)

def paths():
    rng=random.Random(SEED)
    common={
        "constant":[10]*18,
        "rally":[10]+list(range(11,28)),
        "decline":[10,10,9,9,8,8,7,7,6,6,5,5,4,4,3,3,2,1],
        "oscillation":[10,12,8,12,8,12,8,12,8,12,8,12,8,12,8,12,8,10],
        "round_trip":[10,12,15,20,25,30,25,20,15,12,10,8,5,4,5,8,10,10],
        "crash_gap":[10,10,11,11,10,3,2,1,1,2,3,4,5,6,7,8,9,10],
        "boundary":[10,5,20,5,20,10,9,11,6,15,4,21,5,20,10,5,20,10],
        "seeded":[10]+[rng.randint(3,25) for _ in range(17)],
    }
    for name,r in common.items():
        yield name,tuple(F(s) for s in r)
    yield "small_price",tuple(F(s,100) for s in common["oscillation"])
    yield "large_price",tuple(F(s*1000) for s in common["round_trip"])

def make_evidence(roots):
    bundle=fixture()
    rows=bundle["ohlcv"]["data"]["attributes"]["ohlcv_list"]
    start=min(r[0] for r in rows)
    closes=[r*r for r in roots]
    def string(f): return format(dec(f),"f")
    candles=[]
    for i,p in enumerate(closes):
        prev=closes[i-1] if i else p
        candles.append([start+3600*i,string(prev),string(max(p,prev)),string(min(p,prev)),string(p),"100"])
    bundle["ohlcv"]["data"]["attributes"]["ohlcv_list"]=candles[::-1]
    bundle["as_of"]=start+len(candles)*3600
    return normalize_bundle(bundle)

def tangent_oracle(roots,C,sa,sb,weight,eff):
    """Fraction or Decimal; exact when all arguments are rational."""
    s0=roots[0]; p0=s0*s0; a,b=sa*sa,sb*sb
    L=eff*C/(2*s0)
    x0=weight*C/p0; y0=(1-weight)*C
    peak=C; maxdd=C*0; maxshort=C*0
    outside=0; touches=0
    full=[]
    for i,s in enumerate(roots):
        p=s*s; clipped=max(sa,min(sb,s)); pc=clipped*clipped
        # The interior loss is the exact tangent gap of the concave
        # LP value curve. Outside, extend by the boundary derivative.
        gap=L*(clipped-s0)**2/s0
        if s<sa:
            slope=x0-L*(1/sa-1/sb)
            gap+=slope*(p-pc)
        elif s>sb:
            gap+=x0*(p-pc)
        hold=x0*p+y0
        lp=hold-gap
        peak=max(peak,lp)
        maxdd=max(maxdd,100*(peak-lp)/peak)
        maxshort=max(maxshort,100*gap/hold)
        if i:
            outside+=int(s<=sa or s>=sb)
            prev=roots[i-1]
            touches+=int(min(prev,s)<=sa or max(prev,s)>=sb)
        full.append((lp,hold,gap))
    lp,hold,gap=full[-1]
    return {"lower":a,"upper":b,"initial_base_units":x0,"initial_quote_units":y0,
            "actual_base_weight_pct":100*weight,"entry_liquidity_efficiency":eff,
            "max_relative_shortfall_pct":maxshort,"max_close_drawdown_pct":maxdd,
            "terminal_fee_hurdle_quote":gap,"terminal_lp_value_quote":lp,
            "terminal_hold_value_quote":hold,"outside_or_boundary_closes":outside,
            "boundary_touch_intervals":touches}

def exact_controlled(roots,capital,w,eff):
    weight=F(w,100); E=F(eff); C=F(capital); s0=roots[0]
    return tangent_oracle(roots,C,s0*(1-2*(1-weight)/E),s0/(1-2*weight/E),weight,E)

def decimal_offsets(roots,capital,down,up):
    r=[dec(x) for x in roots]; s0=r[0]; p0=s0*s0
    sa=(p0*D(100-down)/100).sqrt()
    sb=(p0*D(100+up)/100).sqrt()
    alpha=1-s0/sb; beta=1-sa/s0
    return tangent_oracle(r,D(capital),sa,sb,alpha/(alpha+beta),2/(alpha+beta))

def run():
    errors={}; checks=0; count={"offset_geometry":0,"exact_rational_exposure":0}
    scenario_records=[]; max_error=D(0)
    def check(actual,expected,label,key):
        nonlocal checks,max_error
        checks+=1
        if isinstance(expected,int):
            if actual!=expected: raise AssertionError((label,key,actual,expected))
            return
        expected=dec(expected); observed=D(actual)
        err=abs(observed-expected)
        errors[key]=max(errors.get(key,D(0)),err)
        if key in ("lower","upper"):
            allowed=max(D("1e-28"),abs(expected)*D("1e-29"))
        else:
            allowed=TOL
            max_error=max(max_error,err)
        if err>allowed: raise AssertionError((label,key,str(observed),str(expected),str(err),str(allowed)))
    with localcontext() as ctx:
        ctx.prec=90
        for name,roots in paths():
            e=make_evidence(roots)
            start_checks=checks
            for capital in CAPITALS:
                for w in controlled.WEIGHTS:
                    for eff in controlled.EFFICIENCIES:
                        label=(name,capital,w,eff)
                        actual=controlled.evaluate(e,capital,w,eff)
                        expected=exact_controlled(roots,capital,w,eff)
                        for k in expected:
                            if k in actual: check(actual[k],expected[k],label,k)
                        count["exact_rational_exposure"]+=1
                for down in raw.OFFSETS:
                    for up in raw.OFFSETS:
                        label=(name,capital,down,up)
                        actual=raw.evaluate(e,capital,down,up)
                        expected=decimal_offsets(roots,capital,down,up)
                        for k in expected:
                            if k in actual: check(actual[k],expected[k],label,k)
                        # Independent inventory comparison against exact engine output.
                        check(actual["initial_base_weight_pct"],expected["actual_base_weight_pct"],label,"initial_base_weight_pct")
                        count["offset_geometry"]+=1
            scenario_records.append({"scenario":name,"completed_closes":len(roots),"scalar_checks":checks-start_checks})
    return {"version":"0.3-experimental","mode":"synthetic","seed":SEED,
            "oracle":"exact rational tangent gap / 90-digit independent normalized geometry",
            "source_sha256":{n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in ("range_lab.py","risk_surface.py","exposure_surface.py","independent_validation.py")},
            "scenario_count":len(scenario_records),"capital_scenarios":list(CAPITALS),
            "candidate_evaluations":sum(count.values()),"evaluations_by_geometry":count,
            "scalar_checks_passed":checks,"maximum_absolute_report_metric_error":str(max_error),
            "absolute_tolerance":str(TOL),"maximum_errors_by_field":{k:str(v) for k,v in sorted(errors.items())},
            "scenarios":scenario_records,
            "limitations":["Synthetic deterministic price scenarios; no market data or live performance claim.","Case count is evaluation count, not distinct strategies.","No fee revenue or trading recommendation. Analytical oracle is derived independently within the same ideal continuous CL model."]}

if __name__=="__main__":
    print(json.dumps(run(),indent=2))
