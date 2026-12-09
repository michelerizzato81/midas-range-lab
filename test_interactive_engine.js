"use strict";
const assert=require("node:assert/strict");
const {spawnSync}=require("node:child_process");
const fs=require("node:fs");
const path=require("node:path");
const E=require("./interactive_engine.js");
const python=process.env.RANGELAB_PYTHON||"python3";
const r=spawnSync(python,["build_interactive.py","--oracle"],{cwd:__dirname,encoding:"utf8",maxBuffer:48*1024*1024,timeout:180000});
if(r.status!==0)throw Error(r.stderr||"Python oracle failed");
const input=JSON.parse(r.stdout);
let checks=0,candidateEvaluations=0,selectionChecks=0,maxError=0;
const fields=["lower","upper","entry_price","initial_base_units","initial_quote_units","initial_base_weight_pct","entry_liquidity_efficiency","max_relative_shortfall_pct","max_close_drawdown_pct","terminal_fee_hurdle_quote","terminal_lp_value_quote","terminal_hold_value_quote","outside_or_boundary_closes","boundary_touch_intervals","intervals"];
function same(actual,expected,label){
 candidateEvaluations++;
 for(const k of fields){
  const key=k==="initial_base_weight_pct"&&"actual_base_weight_pct" in expected?"actual_base_weight_pct":k;
  if(!(key in expected))continue;
  const want=Number(expected[key]),got=actual[k],err=Math.abs(want-got);
  assert.ok(Number.isFinite(got),label+" "+k+" not finite");
  if(k==="outside_or_boundary_closes"||k==="boundary_touch_intervals"||k==="intervals")assert.equal(got,want,label+" "+k);
  else {assert.ok(err<=1e-7,label+" "+k+": "+got+" vs "+want+" (error "+err+")");maxError=Math.max(maxError,err);}
  checks++;
 }
}
const key=(r)=>r.a+":"+r.b;
for(const c of input.cases){
 const rows=input.fixtures[c.name].rows;
 const train=rows.slice(0,c.split),later=rows.slice(c.split-1);
 const og=E.grid(train,c.capital,"offset");
 assert.equal(og.length,289);
 for(let i=0;i<og.length;i++)same(og[i],c.offset.grid[i],c.name+"/offset/"+key(og[i]));
 const of=E.pareto(og).map(key).sort(),ef=c.offset.front.map(x=>x.join(":")).sort();
 assert.deepEqual(of,ef,c.name+" offset Pareto membership");selectionChecks++;
 const chosen=E.lowShortfall(og),want=c.offset.chosen;
 assert.equal(key(chosen),want.lower_offset_pct+":"+want.upper_offset_pct,c.name+" offset selection");selectionChecks++;
 same(E.run(later,c.capital,"offset",chosen.a,chosen.b),c.offset.holdout,c.name+"/offset/holdout");
 for(const g of c.exposure){
  const w=g.target_base_weight_pct,items=E.EFF.map(x=>E.run(train,c.capital,"exposure",w,x));
  for(let i=0;i<items.length;i++)same(items[i],g.calibration[i],c.name+"/exposure/"+key(items[i]));
  assert.deepEqual(E.pareto(items).map(x=>String(x.b)).sort(),g.pareto_efficiencies.slice().sort(),c.name+" exposure Pareto membership "+w);selectionChecks++;
  const ch=E.lowShortfall(items);assert.equal(String(ch.b),g.predeclared_low_shortfall_training.target_efficiency,c.name+" exposure selection "+w);selectionChecks++;
  same(E.run(later,c.capital,"exposure",w,ch.b),g.holdout_same_rule,c.name+"/exposure/holdout/"+w);
 }
 const original=E.review(rows,c.capital,"exposure",50,10,c.split);
 const mutated=rows.map((row,i)=>i<c.split?row.slice():[row[0],200,202,198,200,100]);
 const changed=E.review(mutated,c.capital,"exposure",50,10,c.split);
 assert.deepEqual(original.chosen,changed.chosen,"Later observations must not change rule");selectionChecks++;
 assert.deepEqual(original.candidates,changed.candidates,"Later observations must not change grid");selectionChecks++;
 assert.equal(original.calibration.series[0].lp_value,c.capital);
 assert.equal(original.calibration.series[0].hold_value,c.capital);
}
const rows=input.fixtures.original.rows;
for(const C of [0,99,1000001,Infinity])assert.throws(()=>E.run(rows,C,"exposure",50,10));
for(const [a,b] of [[0,2],[100,2],[50,1],[50,101]])assert.throws(()=>E.run(rows,100,"exposure",a,b));
assert.throws(()=>E.review(rows,100,"exposure",50,10,17));
const report={mode:"synthetic",scenario_count:Object.keys(input.fixtures).length,case_count:input.cases.length,candidate_evaluations:candidateEvaluations,metric_checks:checks,selection_and_no_lookahead_checks:selectionChecks,max_absolute_metric_error:maxError,absolute_tolerance:1e-7,invalid_input_checks:9,all_passed:true};
console.log(JSON.stringify(report,null,2));
