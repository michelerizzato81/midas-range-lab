import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import {pathToFileURL} from "node:url";
import {spawn} from "node:child_process";
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function until(fn,timeout=12000){const t=Date.now();while(Date.now()-t<timeout){try{const x=await fn();if(x)return x}catch{}await sleep(100)}throw Error("Readiness timeout")}
const profile=await fs.mkdtemp(path.join(os.tmpdir(),"midas-rangelab-"));
const chrome=spawn("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",["--headless","--disable-gpu","--disable-background-networking","--no-first-run","--no-default-browser-check","--remote-debugging-port=0","--user-data-dir="+profile,"about:blank"],{stdio:"ignore"});
let ws;
try{
 const portInfo=await until(async()=>await fs.readFile(path.join(profile,"DevToolsActivePort"),"utf8"));
 const dbg=Number(portInfo.split("\n")[0]);
 const page=await until(async()=>{const l=await (await fetch("http://127.0.0.1:"+dbg+"/json/list")).json();return l.find(x=>x.type==="page"&&x.webSocketDebuggerUrl)});
 ws=new WebSocket(page.webSocketDebuggerUrl);
 await new Promise((resolve,reject)=>{ws.addEventListener("open",resolve,{once:true});ws.addEventListener("error",reject,{once:true})});
 let seq=0;const pending=new Map();
 ws.addEventListener("message",e=>{const m=JSON.parse(e.data);if(m.id&&pending.has(m.id)){const p=pending.get(m.id);pending.delete(m.id);m.error?p.reject(Error(m.error.message)):p.resolve(m.result)}});
 const cdp=(method,params={})=>new Promise((resolve,reject)=>{const id=++seq;pending.set(id,{resolve,reject});ws.send(JSON.stringify({id,method,params}))});
 const js=async(expression)=>{const r=await cdp("Runtime.evaluate",{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error("Page JS failed");return r.result.value};
 await cdp("Page.enable");
 const results=[];
 for(const [label,width,height,mobile]of [["desktop",1280,1000,false],["mobile",390,844,true]]){
  await cdp("Emulation.setDeviceMetricsOverride",{width,height,deviceScaleFactor:1,mobile,screenWidth:width,screenHeight:height});
  await cdp("Page.navigate",{url:pathToFileURL(path.resolve("index.html")).href});
  await until(async()=>await js('document.querySelectorAll("#tabs button").length===3 && document.querySelectorAll("#result svg").length===2'));
  const dimensions=await js('({width:innerWidth,client:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth})');
  if(dimensions.width!==width||dimensions.scroll>dimensions.client+1)throw Error("Viewport overflow: "+JSON.stringify(dimensions));
  const checked=[];
  for(let i=0;i<3;i++){
   const actual=await js('(()=>{document.querySelectorAll("#tabs button")['+i+'].click();const x=JSON.parse(document.getElementById("data").textContent).scenarios['+i+'];const n=v=>Number(v).toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});return {mode:x.mode,selected:document.querySelectorAll("#tabs button")['+i+'].getAttribute("aria-pressed"),values:[...document.querySelectorAll(".metric strong")].map(e=>e.textContent),expected:[n(x.final.lp_value),n(x.final.hold_value),n(x.final.fee_hurdle_quote)],charts:document.querySelectorAll("#result svg").length};})()');
   if(actual.mode!=="synthetic"||actual.selected!=="true"||actual.charts!==2||JSON.stringify(actual.values)!==JSON.stringify(actual.expected))throw Error("Scenario mismatch "+i);
   checked.push(actual.values);
  }
  await js('document.querySelectorAll("#tabs button")[0].click();true');
  const screenshot=await cdp("Page.captureScreenshot",{format:"png",fromSurface:true,captureBeyondViewport:false});
  await fs.writeFile(label+".png",Buffer.from(screenshot.data,"base64"));
  results.push({viewport:[width,height],no_horizontal_overflow:true,scenarios_checked:checked.length,mode:"synthetic"});
  console.log(label,JSON.stringify(dimensions),JSON.stringify(checked));
 }
 await fs.writeFile("BROWSER_TEST_SUMMARY.json",JSON.stringify({browser:"isolated Chrome headless",results,mode:"synthetic",live_api_tested:false},null,2)+"\n");
 console.log("Browser interaction tests PASS");
}finally{
 if(ws)ws.close();chrome.kill("SIGTERM");await sleep(500);await fs.rm(profile,{recursive:true,force:true}).catch(()=>{});
}
