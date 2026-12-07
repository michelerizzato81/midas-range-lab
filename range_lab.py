#!/usr/bin/env python3
"""MIDAS RangeLab — idealized concentrated-liquidity risk simulator, not execution software."""
from decimal import Decimal, localcontext, InvalidOperation
import argparse, datetime as dt, json, pathlib, hashlib, re
from urllib.parse import urlencode

VERSION="0.1"
BASE58="123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
CG="https://pro-api.coingecko.com/api/v3/onchain/networks/solana/pools/"
RPC="https://api.mainnet-beta.solana.com"
MAX_BARS=168
D=Decimal

def pubkey(s):
    if not isinstance(s,str) or not re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}",s):raise ValueError("Invalid Solana public address")
    n=0
    for c in s:n=n*58+BASE58.index(c)
    if len(s)-len(s.lstrip("1"))+(n.bit_length()+7)//8!=32:raise ValueError("Invalid public address length")
    return s

def b58(b):
    n=int.from_bytes(b,"big");out=""
    while n:n,r=divmod(n,58);out=BASE58[r]+out
    return "1"*(len(b)-len(b.lstrip(b"\0")))+out

def number(v,allow_zero=False):
    if isinstance(v,bool) or not isinstance(v,(str,int,Decimal)):raise ValueError("Invalid decimal")
    try:n=D(v)
    except (InvalidOperation,ValueError):raise ValueError("Invalid decimal") from None
    if not n.is_finite() or n<0 or (n==0 and not allow_zero) or len(n.as_tuple().digits)>35 or (n!=0 and not -18<=n.adjusted()<=18):
        raise ValueError("Decimal outside model bounds")
    return n

def output(n):
    return format(n.quantize(D("0.00000001")),"f")

def bars(rows,as_of):
    if type(as_of) is not int or as_of<=0:raise ValueError("Invalid as-of time")
    if not isinstance(rows,list) or not 2<=len(rows)<=MAX_BARS:raise ValueError("Require 2–168 complete hourly candles")
    result=[]
    for row in rows:
        if not isinstance(row,list) or len(row)!=6:raise ValueError("Invalid OHLCV shape")
        t,o,h,l,c,v=row
        if type(t) is not int or t<0 or t%3600 or t+3600>as_of:raise ValueError("Unfinished or invalid hourly candle")
        o,h,l,c=map(number,(o,h,l,c));v=number(v,True)
        if h<max(o,c,l) or l>min(o,c,h):raise ValueError("Inconsistent OHLC")
        result.append((t,o,h,l,c,v))
    result.sort(key=lambda x:x[0])
    if any(b[0]-a[0]!=3600 for a,b in zip(result,result[1:])):raise ValueError("Missing or duplicate hourly candles; no interpolation")
    return result

def request_specs(pool,as_of):
    """Fixed read-only provider requests for an independently authorized transport."""
    pool=pubkey(pool)
    if type(as_of) is not int or as_of<3600:raise ValueError("Invalid as-of")
    # Exclude the current in-progress candle.
    end=as_of-as_of%3600-1
    query=urlencode({"aggregate":"1","before_timestamp":end,"limit":MAX_BARS,"currency":"token","token":"base","include_empty_intervals":"true"})
    return {
        "ohlcv":{"method":"GET","url":CG+pool+"/ohlcv/hour?"+query},
        "pool":{"method":"GET","url":CG+pool},
        "rpc":{"method":"POST","url":RPC,"body":{"jsonrpc":"2.0","id":1,"method":"getAccountInfo","params":[pool,{"commitment":"finalized","encoding":"base64","dataSlice":{"offset":0,"length":0}}]}}
    }

def normalize_bundle(bundle):
    """Validate a saved provider response; an imported file does not establish provenance."""
    if not isinstance(bundle,dict) or set(bundle)!={"mode","as_of","pool","base_mint","quote_mint","ohlcv","pool_metadata","rpc"}:raise ValueError("Invalid bundle schema")
    mode=bundle["mode"]
    if mode not in ("synthetic","imported_unverified"):raise ValueError("Unrecognized evidence mode")
    a=pubkey(bundle["pool"]);base=pubkey(bundle["base_mint"]);quote=pubkey(bundle["quote_mint"])
    if base==quote:raise ValueError("Identical token mints")
    try:
        market=bundle["pool_metadata"]["data"]
        rel=market["relationships"]
        if market["id"]!="solana_"+a or market["attributes"]["address"]!=a:raise ValueError("Pool mismatch")
        if rel["base_token"]["data"]["id"]!="solana_"+base or rel["quote_token"]["data"]["id"]!="solana_"+quote:raise ValueError("Pool pair mismatch")
        metadata=bundle["ohlcv"]["meta"]
        if metadata["base"]["address"]!=base or metadata["quote"]["address"]!=quote:raise ValueError("OHLCV orientation mismatch")
        if bundle["ohlcv"]["data"]["type"]!="ohlcv_request_response":raise ValueError("Unexpected candle response type")
        rows=bars(bundle["ohlcv"]["data"]["attributes"]["ohlcv_list"],bundle["as_of"])
        rpc=bundle["rpc"]
        if rpc["id"]!=1 or "error" in rpc:raise ValueError("RPC rejected request")
        slot=rpc["result"]["context"]["slot"];account=rpc["result"]["value"]
        if type(slot) is not int or slot<0 or not isinstance(account,dict):raise ValueError("Pool account unavailable")
        if account["executable"] is not False:raise ValueError("Unexpected executable account")
        owner=pubkey(account["owner"])
    except (KeyError,TypeError,AttributeError):raise ValueError("Incomplete provider bundle") from None
    return {"mode":mode,"pool":a,"base_mint":base,"quote_mint":quote,"slot":slot,"owner":owner,"rows":rows,"as_of":bundle["as_of"]}

def units(price,lo,hi):
    """Token quantities for unit liquidity, price in quote per base."""
    z=max(lo,min(hi,price)).sqrt()
    return (D(1)/z-D(1)/hi.sqrt(), z-lo.sqrt())

def simulate(evidence,capital,lower,upper):
    with localcontext() as ctx:
        ctx.prec=70
        capital=number(capital);lo=number(lower);hi=number(upper)
        rows=evidence["rows"];p0=rows[0][4]
        if not lo<p0<hi:raise ValueError("Entry close must lie strictly inside range")
        xu,yu=units(p0,lo,hi)
        liq=capital/(xu*p0+yu)
        x0,y0=xu*liq,yu*liq
        peak=capital;maxdd=D(0);touches=0;outside_closes=0;series=[]
        for i,(t,o,h,l,p,v) in enumerate(rows):
            x,y=units(p,lo,hi);x*=liq;y*=liq
            lp=x*p+y;hold=x0*p+y0
            peak=max(peak,lp);dd=(peak-lp)/peak
            maxdd=max(maxdd,dd)
            if i:
                touches+=int(l<=lo or h>=hi)
                outside_closes+=int(p<=lo or p>=hi)
            shortfall=max(D(0),hold-lp)
            series.append({"close_at":t+3600,"price":output(p),"lp_value":output(lp),"hold_value":output(hold),"fee_hurdle_quote":output(shortfall),"relative_shortfall_pct":output(shortfall/hold*100),"base_units":output(x),"quote_units":output(y),"range_state":"below_or_at_lower" if p<=lo else "above_or_at_upper" if p>=hi else "in_range"})
        return {
            "version":VERSION,"mode":evidence["mode"],"pool":evidence["pool"],"quote_mint":evidence["quote_mint"],
            "entry_price":output(p0),"lower":output(lo),"upper":output(hi),"capital_quote":output(capital),
            "initial_base":output(x0),"initial_quote":output(y0),"intervals_after_entry":len(rows)-1,
            "intervals_touching_or_crossing_boundary":touches,"outside_or_boundary_closes":outside_closes,
            "max_close_drawdown_pct":output(maxdd*100),"final":series[-1],"series":series,
            "rpc_slot":evidence["slot"],"rpc_owner":evidence["owner"],
            "limitations":[
                "Hypothetical ideal continuous concentrated-liquidity model, not a reconstruction of any actual DEX position.",
                "All values are in quote-token units, not necessarily USD. Identical initial token holdings form the passive benchmark.",
                "No fees, incentives, gas, tick rounding, slippage, swaps, rebalancing or prediction. The fee hurdle is a mathematical break-even difference, not forecast earnings.",
                "Entry is the first completed close. Later bar high/low marks a boundary touch, not actual time outside the range. Drawdown uses closes only.",
                "An RPC account observation does not prove DEX identity, historical ownership or liquidity type. Imported data are unverified unless independently authenticated.",
                "No investment recommendation or transaction capability."
            ]
        }

def fixture():
    addr=lambda s:b58(hashlib.sha256(("RangeLab synthetic "+s).encode()).digest())
    pool,base,quote,owner=map(addr,("pool","base","quote","program"))
    start=1760000400
    closes=[100,105,116,128,112,89,76,94,105,110,96,101,118,92,80,103,109,95]
    rows=[]
    for i,c in enumerate(closes):
        o=closes[i-1] if i else c
        rows.append([start+3600*i,str(o),str(max(o,c)+2),str(min(o,c)-2),str(c),"100"])
    return {"mode":"synthetic","as_of":start+3600*len(rows),"pool":pool,"base_mint":base,"quote_mint":quote,
        "ohlcv":{"data":{"type":"ohlcv_request_response","attributes":{"ohlcv_list":rows[::-1]}},"meta":{"base":{"address":base},"quote":{"address":quote}}},
        "pool_metadata":{"data":{"id":"solana_"+pool,"attributes":{"address":pool},"relationships":{"base_token":{"data":{"id":"solana_"+base}},"quote_token":{"data":{"id":"solana_"+quote}}}}},
        "rpc":{"id":1,"result":{"context":{"slot":123456},"value":{"owner":owner,"executable":False}}}}

def demo():
    e=normalize_bundle(fixture())
    return {"mode":"synthetic","title":"RangeLab / synthetic risk replay","scenarios":[{"label":label,**simulate(e,"10000",lo,hi)} for label,lo,hi in (("Tight 90–110","90","110"),("Medium 75–125","75","125"),("Wide 50–150","50","150"))]}

def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("--demo",action="store_true");a.add_argument("--input",type=pathlib.Path);a.add_argument("--capital",default="10000");a.add_argument("--lower");a.add_argument("--upper");x=a.parse_args()
    if x.demo:print(json.dumps(demo(),indent=2));return
    if x.input is None or x.lower is None or x.upper is None:a.error("Use --demo, or --input with --lower and --upper")
    if x.input.stat().st_size>4_000_000:raise ValueError("Input too large")
    bundle=json.loads(x.input.read_text(),parse_float=D)
    bundle["mode"]="imported_unverified" if bundle.get("mode")!="synthetic" else "synthetic"
    print(json.dumps(simulate(normalize_bundle(bundle),x.capital,x.lower,x.upper),indent=2))
if __name__=="__main__":
    try:main()
    except Exception as e:raise SystemExit("Analysis unavailable: "+type(e).__name__)
