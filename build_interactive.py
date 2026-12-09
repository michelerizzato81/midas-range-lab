#!/usr/bin/env python3
"""Build a self-contained synthetic browser demo and its Decimal oracle cases."""
import argparse
import json
from pathlib import Path
import range_lab as engine
import risk_surface as offset
import exposure_surface as controlled

ROOT=Path(__file__).resolve().parent

def fixtures():
    b=engine.fixture()
    start=min(x[0] for x in b["ohlcv"]["data"]["attributes"]["ohlcv_list"])
    out={"original":{"label":"Original fixture","rows":[list(map(float,x)) for x in engine.normalize_bundle(b)["rows"]]}}
    for key,label,prices in [
        ("rally","Rally",[100,103,105,109,115,119,124,130,135,142,148,150,155,162,165,171,174,180]),
        ("decline","Drawdown",[100,98,97,96,94,92,89,85,80,74,67,61,58,50,45,38,33,30]),
        ("oscillation","Volatile round trip",[100,115,90,120,88,125,85,112,92,110,95,100,75,105,80,118,92,100]),
        ("flat","Constant price",[100]*18)]:
        rows=[]
        for i,p in enumerate(prices):
            prev=prices[i-1] if i else p
            rows.append([start+3600*i,prev,max(prev,p)+2,min(prev,p)-2,p,100])
        out[key]={"label":label,"rows":rows}
    return out

def evidence(data):
    b=engine.fixture()
    b["ohlcv"]["data"]["attributes"]["ohlcv_list"]=[
        [int(r[0]),*[str(x) for x in r[1:]]] for r in data["rows"]][::-1]
    b["as_of"]=int(data["rows"][-1][0])+3600
    return engine.normalize_bundle(b)

def oracle():
    cases=[]
    for name,data in fixtures().items():
        e=evidence(data)
        for capital in ("100","10000"):
            for split in (8,12):
                a=offset.report(e,capital,split=split)["analysis"]
                b=controlled.compare(e,capital,split=split)
                cases.append({"name":name,"capital":int(capital),"split":split,
                    "offset":{"grid":a["training_grid"],"front":a["pareto_offsets"],
                    "chosen":a["predeclared_holdout_replays"][0]["training"],
                    "holdout":a["predeclared_holdout_replays"][0]["holdout"]},
                    "exposure":b["groups"]})
    return {"fixtures":fixtures(),"cases":cases}

def build():
    template=(ROOT/"interactive_template.html").read_text()
    js=(ROOT/"interactive_engine.js").read_text()
    assert template.count("/*__ENGINE__*/")==template.count("/*__FIXTURES__*/")==1
    page=template.replace("/*__ENGINE__*/",js).replace("/*__FIXTURES__*/",json.dumps(fixtures(),separators=(",",":"),allow_nan=False))
    (ROOT/"docs"/"interactive.html").write_text(page)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--oracle",action="store_true")
    args=p.parse_args()
    if args.oracle:print(json.dumps(oracle(),separators=(",",":")))
    else:build()
