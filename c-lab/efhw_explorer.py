"""Create an offline, self-contained explorer from the verified CSVs."""
import csv
import json
import sys
from pathlib import Path


def read(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def render(folder):
    by_band = {}
    for row in read(folder/'points.csv'):
        band = by_band.setdefault(row['band_m'], {})
        sample = band.setdefault(row['khz'], [row['MHz'], row['bare'], row['R'], row['X']])
        sample.append([row[k] for k in ('completed','final','ms','moves','state','L','C','side')])
    for row in read(folder/'experiments.csv'):
        if row['mode']=='fine' and row['seed']=='1' and row['khz'] in by_band['40']:
            by_band['40'][row['khz']].append([row[k] for k in
                ('completed','final','ms','moves','state','L','C','side')])
    assert all(len(r)==6+(m=='40') for m,b in by_band.items() for r in b.values())
    content = {m:list(b.values()) for m,b in by_band.items()}
    (folder/'index.html').write_text(PAGE.replace('DATA_HERE',json.dumps(content, separators=(',',':'))),
                                     encoding='utf-8')


PAGE = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>EFHW · Startup Lab</title>
<style>
*{box-sizing:border-box}body{background:#f5f6f4;color:#182933;font:16px/1.5 system-ui;margin:0}
main{max-width:1060px;margin:auto;padding:4vw 3vw}header{font-weight:700;color:#286076;letter-spacing:.1em;font-size:13px}
h1{margin:.2em 0;line-height:1.15;font-size:clamp(26px,5vw,44px)}p{max-width:80ch}
section{background:white;border:1px solid #ccd5d9;border-radius:12px;padding:2vw;margin-top:1em}
select{padding:6px;font:inherit;border:1px solid #98aab1;border-radius:6px;margin-right:1em}
canvas{width:100%;height:280px;touch-action:pan-y;cursor:crosshair}input{width:100%;accent-color:#12566e}
#stats{display:flex;gap:1em;flex-wrap:wrap;font-weight:650;margin:12px 0}
small,footer{color:#4c6169}footer{margin-top:1.4em;font-size:14px}
table{border-collapse:collapse;text-align:right;width:100%;white-space:nowrap;font-variant-numeric:tabular-nums}
th,td{padding:.5em;border-bottom:1px solid #dee5e7}th:first-child,td:first-child{text-align:left}
</style><main><header>SPE STARTUP LAB &nbsp; / &nbsp; 1.3K-FA &nbsp; / &nbsp; JUNE 2026</header>
<h1>EFHW tuning across 660 loads</h1>
<p>Compare each measured antenna load in the simulator. Stock uses a 5 W exciter with foldback. AUTO uses internal 5 W pulses. Counts show completed matches at SWR ≤ 1.50.</p>
<label>Band <select id="band"></select></label>
<label>Plot <select id="metric"><option>Final SWR</option><option>Seconds</option><option>Network changes</option></select></label>
<section><div id="stats"></div><canvas id="plot" aria-label="Simulated searches by frequency"></canvas>
<small>× indicates an incomplete search. Select a point on the plot or use the slider to inspect it.</small>
<input id="pos" type="range" min="0" aria-label="Sample">
<strong id="freq"></strong><div style="overflow:auto"><table>
<thead><tr><th>Firmware</th><th>SWR</th><th>Time (s)</th><th>Changes</th><th>L / C / side</th></tr></thead>
<tbody id="detail"></tbody></table></div></section>
<footer>Stock 12 means early exit and 13 means carrier retry. AUTO 1032 indicates bridge protection and 16 means invalid. The 40 m trial uses the new trim with seed 1. Other AUTO points use v0.25.0. Frequencies shown are the original samples. The simulator uses the nearest kHz. Model predictions have not been qualified on hardware.</footer></main>
<script>
const data=DATA_HERE;
const $=id=>document.getElementById(id),band=$('band'),metric=$('metric'),pos=$('pos'),plot=$('plot');
const names=['Stock','AUTO v0.25','AUTO trim'],colors=['#1d5789','#b34a18','#007362'];
for(const m of Object.keys(data).reverse())band.add(new Option(m+' m',m));
band.value='40';
let rows,count;
function selectBand(){
 rows=data[band.value];count=rows[0].length-4;pos.max=rows.length-1;pos.value=0;
 $('stats').innerHTML=names.slice(0,count).map((n,i)=>'<span style="color:'+colors[i]+'">'+n+' &nbsp; '+rows.filter(r=>+r[4+i][0]&&+r[4+i][1]<=1.5).length+'/'+rows.length+'</span>').join('');
 draw();
}
function draw(){
 const w=plot.clientWidth,h=280,d=devicePixelRatio||1,c=plot.getContext('2d'),j=metric.selectedIndex+1;
 plot.width=w*d;plot.height=h*d;c.scale(d,d);c.font='12px system-ui';
 const x=i=>42+(w-60)*i/(rows.length-1),scale=j===2?1000:1,low=j===1?1:0;
 const top=Math.max(j===1?1.6:1,...rows.flatMap(r=>r.slice(4).map(v=>+v[0]?v[j]/scale:0)));
 const y=v=>220-(v-low)*200/(top-low);
 function line(a,b,u,v,color){c.strokeStyle=color;c.beginPath();c.moveTo(a,b);c.lineTo(u,v);c.stroke()}
 c.fillStyle='#465963';
 for(let i=0;i<=4;i++){let v=low+i*(top-low)/4;line(42,y(v),w-18,y(v),'#dbe3e6');c.fillText(v.toFixed(top>10?0:2),2,y(v)+4)}
 if(j===1)line(42,y(1.5),w-18,y(1.5),'#a66e46');
 c.fillText(rows[0][0]+' MHz',42,274);c.fillText(rows.at(-1)[0]+' MHz',w-99,274);
 line(x(pos.value),8,x(pos.value),254,'#546979');
 rows.forEach((r,i)=>r.slice(4).forEach((v,k)=>{
  const a=x(i),b=y(v[j]/scale),color=colors[k];c.fillStyle=color;
  if(+v[0]){c.beginPath();c.arc(a,b,rows.length>90?1.9:3.5,0,2*Math.PI);c.fill()}
  else{let t=234+10*k;line(a-3,t-3,a+3,t+3,color);line(a-3,t+3,a+3,t-3,color)}
 }));
 const r=rows[pos.value];
 $('freq').textContent=r[0]+' MHz  ·  '+Number(r[2]).toFixed(1)+(+r[3]<0?' − j':' + j')+Math.abs(r[3]).toFixed(1)+' Ω  ·  Untuned SWR '+Number(r[1]).toFixed(3);
 $('detail').innerHTML=r.slice(4).map((v,k)=>'<tr><td style="color:'+colors[k]+'">'+names[k]+'</td><td>'+(+v[0]?v[1]:'Exit '+v[4])+'</td><td>'+(v[2]/1000).toFixed(4)+'</td><td>'+v[3]+'</td><td>'+(+v[0]?v.slice(5).join(' / '):'—')+'</td></tr>').join('');
}
plot.onclick=e=>{pos.value=Math.round((e.offsetX-42)/(plot.clientWidth-60)*(rows.length-1));draw()};
band.onchange=selectBand;pos.oninput=metric.onchange=window.onresize=draw;selectBand();
</script></html>"""


if __name__=='__main__':
    render(Path(sys.argv[1]))
