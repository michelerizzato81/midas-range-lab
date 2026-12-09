#!/usr/bin/env python3
"""Exercise the actual generated static UI in isolated headless Chrome.
No provider access; fixture-only; no browser extensions or existing profile.
"""
import argparse
import html
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parent
HARNESS=r"""<script>
(()=>{let checks=0;const failures=[];const test=(name,ok)=>{checks++;if(!ok)failures.push(name);};
const el=id=>document.getElementById(id);
const change=(id,value)=>{el(id).value=value;el(id).dispatchEvent(new Event('input',{bubbles:true}));};
const count=()=>el('heat').querySelectorAll('button').length;
const read=id=>el(id).textContent;
const visible=id=>!el(id).hidden;
const num=id=>Number(read(id).replace(/[,×%]/g,''));
test("initial valid",visible("results")&&!el("status").classList.contains("error"));
test("default 99 cells",count()===99);
test("three charts",document.querySelectorAll("#results svg").length===3);
test("two lines per replay",el("chart-train").querySelectorAll("polyline").length===2&&el("chart-later").querySelectorAll("polyline").length===2);
test("12/6 chronology",read("cal-count")==="12 closes"&&read("later-count")==="6 later closes");
const baseLP=num("lp"),baseHold=num("hold"),baseShort=num("short");
change("capital","20000");
test("capital doubles terminal LP",Math.abs(num("lp")-2*baseLP)<.031);
test("capital doubles hold",Math.abs(num("hold")-2*baseHold)<.031);
test("shortfall scale invariant",num("short")===baseShort);
change("weight","37");
test("non-grid manual weight",read("range-text").includes("37.00%"));
change("eff","20");
test("efficiency changes",num("actual-eff")===20);
el("heat").querySelector("button").click();
test("heat click changes exposure/efficiency",el("weight").value==="10"&&el("eff").value==="2");
test("heat selected",el("heat").querySelectorAll('[aria-pressed="true"]').length===1);
change("mode","offset");
test("289 offset candidates",count()===289);
test("offset controls visible",!el("offset-a").hidden&&!el("offset-b").hidden&&el("exposure-a").hidden&&el("exposure-b").hidden);
change("down","5");change("up","30");
test("asymmetry updates range",read("range-text").includes("95.0000")&&read("range-text").includes("130.0000"));
change("scenario","decline");
test("different synthetic scenario",num("lp")!==baseLP);
change("split","8");
test("8/10 chronological split",read("cal-count")==="8 closes"&&read("later-count")==="10 later closes");
test("rule table populated",el("rule-table").querySelectorAll("tbody tr").length===5);
change("capital","99");
test("invalid capital rejected",el("results").hidden&&el("status").classList.contains("error"));
el("reset").click();
test("reset restored",visible("results")&&el("mode").value==="exposure"&&el("scenario").value==="original"&&count()===99&&num("lp")===baseLP);
test("no page-level horizontal overflow",document.documentElement.scrollWidth<=document.documentElement.clientWidth+1);
test("no network resources",performance.getEntriesByType("resource").every(r=>!/^https?:/.test(r.name)));
const p=document.createElement("pre");p.id="review-test-result";p.textContent=JSON.stringify({checks,failures,viewport:{width:innerWidth,height:innerHeight},document_width:document.documentElement.scrollWidth});document.body.append(p);
})();
</script>"""
def run(chrome):
    original=(ROOT/"docs"/"interactive.html").read_text()
    results=[]
    with tempfile.TemporaryDirectory(prefix="range-browser-") as tmp:
        tmp=Path(tmp)
        reviewed=original.replace("</body>",HARNESS+"</body>")
        for w,h in ((1440,1000),(390,844)):
            # An isolated same-origin srcdoc iframe provides exact content viewport
            # dimensions, including narrow widths below the browser window minimum.
            f=tmp/("review-"+str(w)+".html")
            wrapper="""<!doctype html><meta charset="utf-8"><style>body{margin:0}iframe{display:block;border:0}</style>"""
            wrapper+=f'<iframe id="subject" width="{w}" height="{h}" srcdoc="{html.escape(reviewed,quote=True)}"></iframe>'
            wrapper+="""<script>const f=document.getElementById("subject");function read(){const p=f.contentDocument?.getElementById("review-test-result");if(!p)return;const q=document.createElement("pre");q.id="review-test-result";q.textContent=p.textContent;document.body.append(q);}f.addEventListener("load",read);</script>"""
            f.write_text(wrapper)
            cmd=[chrome,"--headless=new","--disable-gpu","--no-first-run","--disable-default-apps","--disable-background-networking","--disable-sync","--hide-scrollbars","--force-device-scale-factor=1",f"--window-size={max(800,w+100)},{h+150}",f"--user-data-dir={tmp/('profile-'+str(w))}","--virtual-time-budget=2000","--dump-dom",f.as_uri()]
            p=subprocess.run(cmd,capture_output=True,text=True,timeout=40)
            if p.returncode!=0:raise RuntimeError("Browser did not finish")
            m=re.search(r'<pre id="review-test-result">(.*?)</pre>',p.stdout,re.S)
            if not m:raise RuntimeError("Browser test output absent")
            r=json.loads(html.unescape(m.group(1)))
            if r["failures"]:raise AssertionError(r)
            # Some Chromium headless configurations impose a 500px minimum.
            # Do not silently report requested viewport as measured viewport.
            if r["viewport"]!={"width":w,"height":h}:raise AssertionError(("Viewport mismatch",w,r))
            results.append(r)
    return {"scope":"actual generated offline page; two measured viewports; synthetic only",
            "checks_passed":sum(x["checks"] for x in results),"viewports":results,"all_passed":True}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--chrome",default=shutil.which("chromium") or shutil.which("google-chrome") or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    print(json.dumps(run(p.parse_args().chrome),indent=2))
