#!/usr/bin/env python3
"""RangeLab v0.3 experimental offline risk surface; no trading or prediction."""
import argparse
from decimal import Decimal as D, localcontext
import json
from pathlib import Path
from range_lab import fixture, normalize_bundle, number, units, simulate

OFFSETS=(2,3,4,5,6,8,10,12,15,18,20,25,30,35,40,50,60)
METRICS=("max_relative_shortfall_pct","max_close_drawdown_pct","entry_liquidity_efficiency")
VERSION="0.3-experimental"

def offsets_checked(values):
    seq=tuple(values)
    if not seq or len(seq)>32 or len(set(seq))!=len(seq):
        raise ValueError("Require 1-32 distinct offsets")
    if any(type(x) is not int or not 1<=x<=95 for x in seq):
        raise ValueError("Offsets must be integers between 1 and 95 percent")
    return tuple(sorted(seq))

def bounds(entry, down, up):
    with localcontext() as ctx:
        ctx.prec=35
        lo=entry*(100-down)/100
        hi=entry*(100+up)/100
    if not 0<lo<entry<hi:
        raise ValueError("Degenerate range")
    return lo,hi

def q8(v):
    with localcontext() as ctx:
        ctx.prec=70
        return format(v.quantize(D("0.00000001")),"f")

def evaluate(e,capital,down,up):
    capital=number(capital)
    p=e["rows"][0][4]
    lo,hi=bounds(p,down,up)
    report=simulate(e,capital,lo,hi)
    with localcontext() as ctx:
        ctx.prec=70
        x,y=units(p,lo,hi)
        liquidity=capital/(x*p+y)
        # Relative unit liquidity per unit capital vs ideal full-domain LP at entry.
        efficiency=2*liquidity*p.sqrt()/capital
        base_weight=x*p/(x*p+y)
    peak=max(D(s["relative_shortfall_pct"]) for s in report["series"])
    return {
        "lower_offset_pct":down,"upper_offset_pct":up,
        "lower":format(lo,"f"),"upper":format(hi,"f"),
        "entry_price":format(p,"f"),"initial_base_weight_pct":q8(100*base_weight),
        "entry_liquidity_efficiency":q8(efficiency),
        "max_relative_shortfall_pct":q8(peak),
        "max_close_drawdown_pct":report["max_close_drawdown_pct"],
        "terminal_fee_hurdle_quote":report["final"]["fee_hurdle_quote"],
        "terminal_relative_shortfall_pct":report["final"]["relative_shortfall_pct"],
        "terminal_lp_value_quote":report["final"]["lp_value"],
        "terminal_hold_value_quote":report["final"]["hold_value"],
        "outside_or_boundary_closes":report["outside_or_boundary_closes"],
        "boundary_touch_intervals":report["intervals_touching_or_crossing_boundary"],
        "intervals":report["intervals_after_entry"],
    }

def objective(r):
    # All minimized. Use the same explicit 8-decimal precision as the original engine.
    return (D(r[METRICS[0]]),D(r[METRICS[1]]),-D(r[METRICS[2]]))

def dominates(a,b):
    return all(x<=y for x,y in zip(a,b)) and any(x<y for x,y in zip(a,b))

def pareto(rows):
    points=[objective(r) for r in rows]
    return [r for i,r in enumerate(rows)
            if not any(j!=i and dominates(b,points[i]) for j,b in enumerate(points))]

def grid(e,capital,offsets=OFFSETS):
    offsets=offsets_checked(offsets)
    return [evaluate(e,capital,d,u) for d in offsets for u in offsets]

def representatives(rows):
    # Predeclared selection rules, not trading advice; deterministic tie breaking.
    orders={"min_peak_shortfall":(0,1,2),"min_drawdown":(1,0,2),"max_entry_efficiency":(2,0,1)}
    result={}
    for label,order in orders.items():
        def key(r):
            x=objective(r)
            return tuple(x[i] for i in order)+(r["lower_offset_pct"],r["upper_offset_pct"])
        result[label]=min(rows,key=key)
    return result

def chronological(e,capital,offsets=OFFSETS,split=None):
    rows=e["rows"]
    split=len(rows)*2//3 if split is None else split
    if type(split) is not int or not 3<=split<=len(rows)-2:
        raise ValueError("Require at least 3 training closes and 2 later test closes")
    train={**e,"rows":rows[:split]}
    # Common boundary close is only a fresh entry anchor; all subsequent observations
    # are strictly later and are never used to select the training representatives.
    holdout={**e,"rows":rows[split-1:]}
    train_grid=grid(train,capital,offsets)
    front=pareto(train_grid)
    choices=representatives(train_grid)
    replay=[]
    for label,c in choices.items():
        replay.append({"rule":label,"training":c,
                       "holdout":evaluate(holdout,capital,c["lower_offset_pct"],c["upper_offset_pct"])})
    return {"training_closes":len(train["rows"]),"holdout_later_closes":len(holdout["rows"])-1,
            "anchor_close_at":rows[split-1][0]+3600,
            "training_grid":train_grid,"pareto_count":len(front),
            "pareto_offsets":[[r["lower_offset_pct"],r["upper_offset_pct"]] for r in front],
            "predeclared_holdout_replays":replay}

def report(e,capital="10000",offsets=OFFSETS,split=None):
    capital=number(capital); offsets=offsets_checked(offsets)
    return {"version":VERSION,"mode":e["mode"],"capital_quote":format(capital,"f"),
            "offsets_pct":list(offsets),"candidate_count":len(offsets)**2,
            "quote_mint":e["quote_mint"],"rpc_slot":e["slot"],
            "objectives":["min peak relative shortfall","min close drawdown","max entry liquidity efficiency"],
            "analysis":chronological(e,capital,offsets,split),
            "limitations":[
                "Hypothetical fixed continuous CL ranges; no fees, gas, ticks, slippage, rebalancing or prediction.",
                "Entry efficiency is theoretical unit liquidity per capital relative to a full-domain position, not earned fees.",
                "Each LP is compared with its own identical starting passive holdings; asymmetric ranges have different initial base exposure.",
                "Training Pareto points and three predeclared exemplars are descriptive, not recommendations.",
                "Holdout reopens the same relative-offset rule at the final training close; this is a new hypothetical position, not continuation of the original position.",
                "Boundary touches are not time outside range; drawdown and peak shortfall use completed closes.",
                "Synthetic scenarios do not establish live performance. Imported evidence is unverified. Quote units need not be USD."
            ]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    source=p.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo",action="store_true")
    source.add_argument("--input",type=Path)
    p.add_argument("--capital",default="10000"); p.add_argument("--split",type=int)
    args=p.parse_args()
    if args.demo:
        bundle=fixture()
    else:
        if args.input.stat().st_size>4_000_000: raise ValueError("Input too large")
        bundle=json.loads(args.input.read_text(),parse_float=D)
        bundle["mode"]="imported_unverified"
    print(json.dumps(report(normalize_bundle(bundle),args.capital,split=args.split),indent=2))

if __name__=="__main__":
    main()
