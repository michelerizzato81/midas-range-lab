"""Generate offline browser demonstration exclusively from the engine's synthetic reports."""
import json
from pathlib import Path
DATA=Path("demo.json")
def render(d):
    if d.get("mode")!="synthetic" or len(d.get("scenarios",[]))!=3 or any(s.get("mode")!="synthetic" for s in d["scenarios"]):
        raise ValueError("Synthetic demonstrations only")
    encoded=json.dumps(d,ensure_ascii=True).replace("<","\\u003c")
    return PAGE.replace("DATA_PLACEHOLDER",encoded)
PAGE='''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>MIDAS RangeLab v0.1</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101a25;color:#e8f0f7;font:15px/1.6 system-ui,sans-serif}main{max-width:1060px;margin:auto;padding:35px 22px}.eyebrow{color:#74d7ba;font-size:12px;letter-spacing:.13em;font-weight:800}h1{font-size:clamp(34px,6vw,56px);line-height:1.04;letter-spacing:-.05em;margin:8px 0}h2{font-size:20px;margin:0 0 15px}p{margin:8px 0}.muted{color:#aec0d2}.notice{padding:12px 16px;background:#293141;border-left:4px solid #e8ba72;margin:22px 0}.notice b{color:#e8ba72}.panel,.metric{border:1px solid #394e61;background:#182838;padding:20px;border-radius:12px;margin:14px 0}.tabs{display:flex;gap:8px;flex-wrap:wrap}button{background:#1d3043;border:1px solid #516980;border-radius:6px;color:#e8f0f7;font:inherit;padding:9px 16px;cursor:pointer}button[aria-pressed=true]{background:#74d7ba;color:#11292c;font-weight:700}button:focus-visible{outline:2px solid white;outline-offset:3px}.metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}.metric{margin:0}.metric small{display:block;color:#aec0d2}.metric strong{display:block;font-size:clamp(20px,3vw,31px);letter-spacing:-.04em;font-variant-numeric:tabular-nums;margin:5px 0}.legend{display:flex;flex-wrap:wrap;gap:18px;font-size:13px;margin:6px 0}.dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px}.chart{width:100%;height:auto;display:block}.row{display:flex;justify-content:space-between;gap:12px;border-bottom:1px solid #394e61;padding:10px 0}.row strong{text-align:right;font-variant-numeric:tabular-nums}footer{color:#aec0d2;font-size:13px;margin-top:24px}a{color:#74d7ba}details{margin-top:16px}summary{cursor:pointer;color:#74d7ba}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:11px}@media(max-width:600px){main{padding:22px 14px}.metrics{grid-template-columns:1fr}.panel{padding:16px}.metric{padding:12px}.tabs button{flex:1;min-width:100px}}
</style></head><body><main>
<header><span class="eyebrow">MIDAS / TRADING &amp; FINANCIAL MARKETS / v0.1</span><h1>RangeLab</h1><p class="muted">Replay the risk of a hypothetical concentrated-liquidity position, without placing an order.</p></header>
<div class="notice"><b>SYNTHETIC SCENARIOS</b> — no market quotes, executable orders, trading signals or realized profits. Values are quote-token units.</div>
<nav id="tabs" class="tabs" aria-label="Select model range"></nav>
<section id="result" aria-live="polite"></section>
<div class="panel"><h2>Method and limitations</h2><p>The model begins at the first completed hourly close. It compares a fixed, continuous LP range against holding its identical starting base and quote token quantities. Fees, gas, rewards, tick rounding and rebalancing are excluded. The shortfall is the mathematical amount required to equal the passive benchmark, not an earnings forecast. Bar highs and lows indicate touches, not exact time outside the range.</p><p>Live adapter design: <a href="https://docs.coingecko.com/reference/pool-ohlcv-contract-address">CoinGecko pool OHLCV</a> in quote-token units, <a href="https://docs.coingecko.com/reference/pool-address">CoinGecko pool metadata</a>, and <a href="https://solana.com/docs/rpc/http/getaccountinfo">Solana account evidence</a>. Data provided by CoinGecko when authorized data are used. No live market evidence is included in this demo.</p></div>
<footer>RangeLab v0.1 · research and educational prototype · no execution or investment recommendations.</footer>
<script type="application/json" id="data">DATA_PLACEHOLDER</script><script>
"use strict";
const d=JSON.parse(document.getElementById("data").textContent),tabs=document.getElementById("tabs"),root=document.getElementById("result");
const E=(tag,text,klass)=>{const a=document.createElement(tag);if(text!=null)a.textContent=text;if(klass)a.className=klass;return a};
const N=(v)=>Number(v).toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});
const S=(tag,attrs,text)=>{const a=document.createElementNS("http://www.w3.org/2000/svg",tag);for(const[k,v]of Object.entries(attrs))a.setAttribute(k,String(v));if(text!=null)a.textContent=text;return a};
const makeChart=(series,fields)=>{const W=900,H=275,L=86,R=28,T=20,B=40,ys=series.flatMap(x=>fields.map(f=>Number(x[f[0]]))),lo=Math.min(...ys),hi=Math.max(...ys),pad=(hi-lo||Math.max(1,hi))*.12,min=lo-pad,max=hi+pad,x=i=>L+i*(W-L-R)/(series.length-1),y=v=>T+(max-Number(v))*(H-T-B)/(max-min);const svg=S("svg",{viewBox:"0 0 "+W+" "+H,role:"img","aria-label":fields.map(f=>f[1]).join(" and ")+" across completed observations",class:"chart"});
for(let i=0;i<5;i++){const v=min+(max-min)*i/4;svg.append(S("line",{x1:L,x2:W-R,y1:y(v),y2:y(v),stroke:"#3c5269","stroke-width":1}),S("text",{x:L-9,y:y(v)+4,fill:"#aec0d2","font-size":15,"text-anchor":"end"},N(v)))}
for(let i=0;i<series.length;i+=Math.max(1,Math.ceil(series.length/6)))svg.append(S("text",{x:x(i),y:H-11,fill:"#aec0d2","font-size":15,"text-anchor":"middle"},"#"+i));
for(const [field,label,color]of fields)svg.append(S("polyline",{points:series.map((r,i)=>x(i)+","+y(r[field])).join(" "),fill:"none",stroke:color,"stroke-width":3,"stroke-linejoin":"round","stroke-linecap":"round"}));return svg};
const legend=fields=>{const box=E("div",null,"legend");for(const [field,label,color]of fields){const item=E("span"),dot=E("span",null,"dot");dot.style.background=color;item.append(dot,document.createTextNode(label));box.append(item)}return box};
function show(i){const r=d.scenarios[i];tabs.querySelectorAll("button").forEach((b,j)=>b.setAttribute("aria-pressed",String(i===j)));root.replaceChildren();const metrics=E("div",null,"metrics");for(const [label,value,description]of [["Final LP value",N(r.final.lp_value),"Quote-token units"],["Passive benchmark",N(r.final.hold_value),"Identical starting holdings"],["Fee hurdle",N(r.final.fee_hurdle_quote),"Difference to passive benchmark"]]){const card=E("div",null,"metric");card.append(E("small",label),E("strong",value),E("small",description));metrics.append(card)}root.append(metrics);
const f=[["lp_value","Model LP value","#74d7ba"],["hold_value","Passive holdings","#8ba4fb"]],p=E("div",null,"panel");p.append(E("h2","Value replay · completed hourly closes"),legend(f),makeChart(r.series,f));root.append(p);
const q=E("div",null,"panel");q.append(E("h2","Price path and range"),E("p","Entry "+N(r.entry_price)+" · range "+N(r.lower)+" – "+N(r.upper),"muted"));
const prices=r.series.map(s=>({...s,lower:r.lower,upper:r.upper})),pf=[["price","Base price in quote units","#74d7ba"],["lower","Lower bound","#e8ba72"],["upper","Upper bound","#8ba4fb"]];q.append(legend(pf),makeChart(prices,pf));root.append(q);
const z=E("div",null,"panel");z.append(E("h2","Risk measures"));
for(const [name,value]of [["Intervals touching or crossing a boundary",r.intervals_touching_or_crossing_boundary+" / "+r.intervals_after_entry],["Closes at or outside the range",r.outside_or_boundary_closes+" / "+r.intervals_after_entry],["Maximum close-based drawdown",N(r.max_close_drawdown_pct)+"%"],["Final relative shortfall",N(r.final.relative_shortfall_pct)+"%"]]){const row=E("div",null,"row");row.append(E("span",name),E("strong",value));z.append(row)}
const detail=E("details");detail.append(E("summary","Inspect full synthetic report"),E("pre",JSON.stringify(r,null,2)));z.append(detail);root.append(z)}
d.scenarios.forEach((s,i)=>{const b=E("button",s.label);b.type="button";b.addEventListener("click",()=>show(i));tabs.append(b)});show(0);
</script></body></html>'''
if __name__=="__main__":
    d=json.loads(DATA.read_text())
    Path("docs").mkdir(exist_ok=True)
    Path("docs/index.html").write_text(render(d),encoding="utf-8")
    print("Offline HTML generated:",len(d["scenarios"]),"synthetic scenarios")
