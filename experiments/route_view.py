"""Standalone viewer for firmware-free captures."""

import csv
import json
from pathlib import Path

root = Path(__file__).parent.parent / "hardware"
with (root / "route-edges.csv").open(encoding="utf8") as f:
    data = list(csv.DictReader(f))
html = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Startup Lab | Filter timing</title>
<style>body{background:#0b1622;color:#e2f1ff;font:16px system-ui;margin:4% auto;width:min(1160px,94%)}strong{color:#74e2cf}select,button{background:#1a3148;color:white;border:1px solid #55718b;padding:10px;border-radius:6px;margin:4px}p{line-height:1.5}svg{width:100%;font:14px monospace;background:#112335;border-radius:10px}text{fill:#d6edff}pre{overflow:auto;color:#a7e8f0;padding:10px}small{color:#a3bdd1}</style>
<strong>SPE STARTUP LAB &nbsp; / &nbsp; STOCK APPLICATIONS</strong>
<h1>Keyed filter transitions</h1>
<select id="build" aria-label="Firmware"></select>
<select id="phase" aria-label="Transition"><option value="7140">14.060 to 7.140 MHz</option><option value="back">7.160 to 14.060 MHz</option></select>
<button id="zoom">Zoom to switching</button>
<p id="status"></p>
<svg id="scope" viewBox="0 0 1050 478"></svg>
<p>Shading marks the interval between the first and final filter changes. A vertical line marks a single change. Times are simulation milliseconds from the frequency step. The 2K trace shows the decoder command. All other models show raw band bits.</p>
<small>Logic levels and modelled drive samples only. No physical RF, coil or contact measurements. A low line may also be an unassigned pad.</small>
<pre id="values"></pre>
<script>
const data=CAPTURES, el=id=>document.getElementById(id), fw=el("build"), ph=el("phase")
let zoomed=false
for (const s of new Set(data.map(r=>r.build)))fw.add(new Option(s,s))
fw.value="08_06_26_A_V3.pk2"
function draw(){
const rows=data.filter(r=>r.build===fw.value&&r.phase===ph.value)
const dec=fw.value.endsWith("pk1")
const changes=rows.filter((r,i)=>i&&r.filter!==rows[i-1].filter)
const first=+changes[0].ms,last=+changes.at(-1).ms
const pad=Math.max(0.25,(last-first)*0.6), left=zoomed?first-pad:0,right=zoomed?last+pad:500
const x=t=>145+870*(t-left)/(right-left)
const hex=r=>Number(r.filter).toString(16).padStart(2,"0").toUpperCase()
el("status").textContent="Filter "+[rows[0],...changes].map(hex).join(" → ")+" hex   |   "+first.toFixed(2)+" ms   |   "+(changes.length>1?(last-first).toFixed(2)+" ms intermediate command":"single transition")
let s='<defs><clipPath id="plot"><rect x="145" width="870" height="460"/></clipPath></defs>'
for(let i=0;i<=5;i++){
let t=left+(right-left)*i/5
s+='<path stroke="#385168" d="M'+x(t)+' 30 V455"/><text text-anchor="middle" x="'+x(t)+'" y="22">'+t.toFixed(2)+'</text>'}
s+='<rect x="'+x(first)+'" y="32" width="'+Math.max(2,x(last)-x(first))+'" height="420" fill="#f9bb4e" opacity=".34"/>'
let tracks=[[dec?"Decoder 2":"20 m",r=>dec?+r.filter===2:r.filter&32],[dec?"Decoder 4":"40 m",r=>dec?+r.filter===4:r.filter&128],...["K_OUT","RF1","RA7","RD6","peer_RF0"].map(n=>[n,r=>+r[n]]),["ALC1 select",r=>r.ALC&1],["ALC2 select",r=>r.ALC&2],["P0 / 255",r=>r.P0/255]]
tracks.forEach(([name,get],j)=>{
let y=68+j*41, path=''
for(let r of rows)path+=(path?'H'+x(r.ms)+' V':'M'+x(r.ms)+' ')+(y-24*(j===9?get(r):Number(!!get(r))))
s+='<text x="14" y="'+(y-6)+'">'+name+'</text><path clip-path="url(#plot)" stroke="'+(j<2?'#ffc969':'#65dac8')+'" stroke-width="2.5" fill="none" d="'+path+'H1015"/>'})
el("scope").innerHTML=s
el("values").textContent="     ms   filter  K_OUT   RF1   RA7   RD6   CPU2 RF0   ALC   P0   P1   model W"+String.fromCharCode(10)+rows.map(r=>[r.ms,hex(r),r.K_OUT,r.RF1,r.RA7,r.RD6,r.peer_RF0,r.ALC,r.P0,r.P1,r.exciter_W].map((v,i)=>v.padStart([7,9,7,6,6,6,11,6,5,5,10][i])).join("")).join(String.fromCharCode(10))
}
fw.onchange=ph.onchange=draw
el("zoom").onclick=()=>{zoomed=!zoomed;el("zoom").textContent=zoomed?"Full timeline":"Zoom to switching";draw()}
draw()
</script>"""
(root / "route-view.html").write_text(
    html.replace("CAPTURES", json.dumps(data, separators=(",", ":"))), encoding="utf8"
)
