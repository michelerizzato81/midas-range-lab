#!/usr/bin/env python3
"""Exposure-controlled RangeLab risk surface, experimental; offline and descriptive."""
import argparse, json
from decimal import Decimal as D, localcontext
from pathlib import Path
from range_lab import fixture,normalize_bundle,number,units,simulate
from risk_surface import objective,pareto,q8

WEIGHTS=(10,20,30,40,50,60,70,80,90)
EFFICIENCIES=(2,3,4,5,8,10,15,20,30,50,100)

def design_range(entry,weight_pct,efficiency):
    p=number(entry)
    if type(weight_pct) is not int or not 1<=weight_pct<=99:
        raise ValueError("Initial base exposure must be an integer percent from 1 to 99")
    e=number(efficiency)
    with localcontext() as c:
        c.prec=35
        w=D(weight_pct)/100
        if e<=2*max(w,1-w):
            raise ValueError("Efficiency incompatible with a finite two-sided range")
        a=1-2*(1-w)/e
        b=1-2*w/e
        lower=p*a*a; upper=p/(b*b)
    if not 0<lower<p<upper:
        raise ValueError("Degenerate range")
    return number(lower),number(upper)

def evaluate(e,capital,weight_pct,efficiency):
    p=e["rows"][0][4]; cap=number(capital)
    lo,hi=design_range(p,weight_pct,efficiency)
    r=simulate(e,cap,lo,hi)
    with localcontext() as ctx:
        ctx.prec=70
        x,y=units(p,lo,hi)
        actual_w=100*x*p/(x*p+y)
        actual_eff=2*p.sqrt()/(x*p+y)
    peak=max(D(s["relative_shortfall_pct"]) for s in r["series"])
    return {"target_base_weight_pct":weight_pct,"target_efficiency":format(number(efficiency),"f"),
            "actual_base_weight_pct":q8(actual_w),"entry_liquidity_efficiency":q8(actual_eff),
            "lower":format(lo,"f"),"upper":format(hi,"f"),"entry_price":format(p,"f"),
            "initial_base_units":r["initial_base"],"initial_quote_units":r["initial_quote"],
            "max_relative_shortfall_pct":q8(peak),"max_close_drawdown_pct":r["max_close_drawdown_pct"],
            "terminal_fee_hurdle_quote":r["final"]["fee_hurdle_quote"],
            "terminal_lp_value_quote":r["final"]["lp_value"],"terminal_hold_value_quote":r["final"]["hold_value"],
            "outside_or_boundary_closes":r["outside_or_boundary_closes"],"intervals":r["intervals_after_entry"]}

def group(e,capital,weight,efficiencies):
    rows=[evaluate(e,capital,weight,x) for x in efficiencies]
    # At a given exposure, all rows have identical initial passive holdings
    # to the eight-decimal reporting precision of the original engine.
    return rows

def compare(e,capital="10000",split=None,weights=WEIGHTS,efficiencies=EFFICIENCIES):
    weights=tuple(weights); efficiencies=tuple(efficiencies)
    if not weights or not efficiencies or len(weights)>32 or len(efficiencies)>32:
        raise ValueError("Grid must be nonempty and at most 32 x 32")
    if len(set(weights))!=len(weights) or len({number(x) for x in efficiencies})!=len(efficiencies):
        raise ValueError("Duplicate grid parameter")
    rows=e["rows"]; split=len(rows)*2//3 if split is None else split
    if type(split) is not int or not 3<=split<=len(rows)-2:
        raise ValueError("Need at least three calibration closes and two later closes")
    train={**e,"rows":rows[:split]}; test={**e,"rows":rows[split-1:]}
    groups=[]
    for w in weights:
        g=group(train,capital,w,efficiencies); front=pareto(g)
        # Exemplar fixed before holdout: minimize peak shortfall at this exposure.
        chosen=min(g,key=lambda r:objective(r)+(D(r["target_efficiency"]),))
        holdout=evaluate(test,capital,w,chosen["target_efficiency"])
        groups.append({"target_base_weight_pct":w,"calibration":g,
                       "pareto_efficiencies":[r["target_efficiency"] for r in front],
                       "predeclared_low_shortfall_training":chosen,
                       "holdout_same_rule":holdout})
    return {"version":"0.3-experimental","mode":e["mode"],"capital_quote":format(number(capital),"f"),
            "candidate_count":len(weights)*len(efficiencies),"calibration_closes":split,
            "holdout_later_closes":len(rows)-split,"anchor_close_at":rows[split-1][0]+3600,
            "groups":groups,
            "formula":{"w":"initial base-value fraction","E":"entry unit-liquidity efficiency vs full range",
                       "lower":"P0*(1-2*(1-w)/E)^2","upper":"P0/(1-2*w/E)^2",
                       "constraint":"0<w<1 and E>2*max(w,1-w)"},
            "limitations":["Each Pareto comparison is within one fixed initial base exposure, not across different exposures.",
                           "Hypothetical fixed continuous CL positions, no fees or execution; efficiency is not yield.",
                           "Holdout reopens the preselected relative rule at the last calibration close, not the same absolute range.",
                           "No live performance claim; input bundles are imported_unverified unless generated internally as synthetic.",
                           "The low-shortfall exemplar is descriptive and not an investment recommendation."]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    source=p.add_mutually_exclusive_group(required=True); source.add_argument("--demo",action="store_true"); source.add_argument("--input",type=Path)
    p.add_argument("--capital",default="10000"); p.add_argument("--split",type=int)
    a=p.parse_args()
    if a.demo: bundle=fixture()
    else:
        if a.input.stat().st_size>4_000_000: raise ValueError("Input too large")
        bundle=json.loads(a.input.read_text(),parse_float=D); bundle["mode"]="imported_unverified"
    print(json.dumps(compare(normalize_bundle(bundle),a.capital,a.split),indent=2))

if __name__=="__main__":
    main()
