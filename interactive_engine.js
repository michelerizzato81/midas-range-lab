/* RangeLab Interactive: bounded synthetic-only Number approximation.
 * Python Decimal is the reference implementation. No network or execution.
 */
(function(root,factory){const api=factory();if(typeof module==="object"&&module.exports)module.exports=api;else root.RangeInteractive=api;})(typeof globalThis!=="undefined"?globalThis:this,function(){
"use strict";
const OFFSETS=Object.freeze([2,3,4,5,6,8,10,12,15,18,20,25,30,35,40,50,60]);
const WEIGHTS=Object.freeze([10,20,30,40,50,60,70,80,90]);
const EFF=Object.freeze([2,3,4,5,8,10,15,20,30,50,100]);
const q8=x=>Math.round(x*1e8)/1e8;
function check(rows,C){
 if(!Array.isArray(rows)||rows.length<3||rows.length>168||!Number.isFinite(C)||C<100||C>1000000)throw Error("Unsupported replay");
 for(const r of rows){
  if(!Array.isArray(r)||r.length!==6||r.some(x=>!Number.isFinite(x))||r.slice(1,5).some(x=>x<=0||x>1000000)||r[2]<Math.max(r[1],r[3],r[4])||r[3]>Math.min(r[1],r[2],r[4]))throw Error("Invalid candle");
 }
 for(let i=1;i<rows.length;i++)if(rows[i][0]-rows[i-1][0]!==3600)throw Error("Missing hourly candle");
}
function bounds(p,mode,a,b){
 if(!Number.isFinite(p)||p<=0)throw Error("Invalid entry");
 if(mode==="exposure"){
  if(!Number.isInteger(a)||a<1||a>99||!Number.isFinite(b)||b<2||b>100)throw Error("Invalid exposure or efficiency");
  const w=a/100,E=b;
  if(E<=2*Math.max(w,1-w))throw Error("Invalid finite range");
  return [p*(1-2*(1-w)/E)**2,p/(1-2*w/E)**2];
 }
 if(mode==="offset"&&Number.isInteger(a)&&Number.isInteger(b)&&a>=2&&a<=60&&b>=2&&b<=60)return [p*(1-a/100),p*(1+b/100)];
 throw Error("Invalid range geometry");
}
function run(rows,C,mode,a,b){
 check(rows,C);
 const p0=rows[0][4],[lo,hi]=bounds(p0,mode,a,b),sa=Math.sqrt(lo),sb=Math.sqrt(hi),s0=Math.sqrt(p0);
 const xu=1/s0-1/sb,yu=s0-sa,L=C/(xu*p0+yu),x0=xu*L,y0=yu*L;
 let peak=C,maxdd=0,maxshort=0,outside=0,touches=0;
 const below=(x,y)=>x<=y+1e-12*Math.max(Math.abs(x),Math.abs(y));
 const above=(x,y)=>x>=y-1e-12*Math.max(Math.abs(x),Math.abs(y));
 const series=rows.map((r,i)=>{
  const p=r[4],z=Math.sqrt(Math.max(lo,Math.min(hi,p)));
  const lp=i===0?C:L*((1/z-1/sb)*p+z-sa),hold=i===0?C:x0*p+y0;
  const gap=Math.max(0,hold-lp),short=100*gap/hold;
  peak=Math.max(peak,lp);maxdd=Math.max(maxdd,100*(peak-lp)/peak);maxshort=Math.max(maxshort,short);
  if(i){outside+=+(below(p,lo)||above(p,hi));touches+=+(below(r[3],lo)||above(r[2],hi));}
  return {close_at:r[0]+3600,price:p,lp_value:lp,hold_value:hold,fee_hurdle_quote:gap,relative_shortfall_pct:short};
 });
 const final=series[series.length-1];
 return {mode,a,b,lower:lo,upper:hi,entry_price:p0,initial_base_units:x0,initial_quote_units:y0,
 initial_base_weight_pct:100*x0*p0/C,entry_liquidity_efficiency:2*L*s0/C,
 max_relative_shortfall_pct:maxshort,max_close_drawdown_pct:maxdd,
 terminal_fee_hurdle_quote:final.fee_hurdle_quote,terminal_lp_value_quote:final.lp_value,terminal_hold_value_quote:final.hold_value,
 outside_or_boundary_closes:outside,boundary_touch_intervals:touches,intervals:rows.length-1,series};
}
function obj(r){return [q8(r.max_relative_shortfall_pct),q8(r.max_close_drawdown_pct),-q8(r.entry_liquidity_efficiency)];}
function dominates(a,b){return a.every((x,i)=>x<=b[i])&&a.some((x,i)=>x<b[i]);}
function pareto(rows){const points=rows.map(obj);return rows.filter((_,i)=>!points.some((b,j)=>j!==i&&dominates(b,points[i])));}
function lowShortfall(rows){
 if(!rows.length)throw Error("Empty grid");
 return rows.slice().sort((a,b)=>{const x=obj(a),y=obj(b);for(let i=0;i<3;i++){if(x[i]!==y[i])return x[i]-y[i];}return a.a-b.a||a.b-b.b;})[0];
}
function grid(rows,C,mode){return (mode==="exposure"?WEIGHTS:OFFSETS).flatMap(a=>(mode==="exposure"?EFF:OFFSETS).map(b=>run(rows,C,mode,a,b)));}
function review(rows,C,mode,a,b,split){
 check(rows,C);
 if(!Number.isInteger(split)||split<3||split>rows.length-2)throw Error("Invalid calibration split");
 const train=rows.slice(0,split),later=rows.slice(split-1);
 const candidates=grid(train,C,mode);
 // For fixed-exposure mode, Pareto and training choice stay within one weight.
 const group=mode==="exposure"?EFF.map(E=>run(train,C,mode,a,E)):candidates;
 const selected=lowShortfall(group);
 return {calibration:run(train,C,mode,a,b),manual_later:run(later,C,mode,a,b),
 candidates,front:pareto(group),chosen:selected,holdout:run(later,C,mode,selected.a,selected.b),
 training_closes:split,later_closes:rows.length-split,anchor_close_at:train[train.length-1][0]+3600};
}
return Object.freeze({OFFSETS,WEIGHTS,EFF,bounds,run,grid,pareto,lowShortfall,review});
});
