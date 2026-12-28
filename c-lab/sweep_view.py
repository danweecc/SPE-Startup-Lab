"""Render a standalone interactive view of the two measured series."""
import csv,json,sys
from pathlib import Path


def render(src,out):
    with Path(src).open() as f:
        rows=list(csv.DictReader(f))
    payload=json.dumps(rows,separators=(',',':')).replace('<',r'\u003c')
    Path(out).write_text(TEMPLATE.replace('DATA_HERE',payload),encoding='utf8')


TEMPLATE="""<!doctype html><html lang=en><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>TR0003 · Startup Lab</title>
<style>
body{background:#101923;color:#e4ecf3;font:15px system-ui;margin:2em auto;width:min(1180px,94%)}
h1{font-size:30px;margin:8px 0}small,p{color:#b8c7d7}strong{color:#68e2c0}
select{background:#1d3042;color:white;padding:9px;border:1px solid #456179;border-radius:6px;margin:6px 12px 6px 0}
#metrics{display:flex;gap:10px;flex-wrap:wrap;margin:16px 0}article{flex:1;background:#1b2b3b;padding:13px;border-radius:8px;min-width:150px}
b{display:block;font-size:22px;margin-top:4px}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
td,th{padding:9px;text-align:right;border-bottom:1px solid #304457;white-space:nowrap}
th{position:sticky;top:0;background:#233a50}tr:hover{background:#24384a}
.a{color:#63dfc2}.s{color:#ffbd68}#grid{overflow:auto;max-height:55vh}
.track{min-width:120px;display:block;height:6px;background:#2e4456;margin:3px}
i{display:block;height:100%}p{line-height:1.55;max-width:95ch}
</style>
<small>SPE STARTUP LAB &nbsp; / &nbsp; OFFLINE BENCHMARK</small>
<h1>TR0003 · Tuning under load</h1>
<p>Measured antenna impedances, simulated amplifier. Each pair starts from a fresh fixture. Times are simulated. Choose a build to inspect every measured frequency in its tuning windows.</p>
<label>Build <select id=build></select></label>
<label>Band <select id=band></select></label>
<label>View <select id=filter><option value=all>All trials</option><option value=both>Both completed</option>
<option value=one>Only one completed</option><option value=slow>Original over 10 s</option></select></label>
<div id=metrics></div>
<p><span class=s>Original</span> and <span class=a>AUTO</span> bars show elapsed time relative to the longest displayed run. Medians compare the same completed pairs. A dash indicates no completed match. An asterisk marks an extended tuning window. A dagger indicates that the stock radio route required a 5.350 MHz preload.</p>
<div id=grid><table><thead><tr><th>kHz</th><th>Bare SWR</th><th class=s>Original</th><th class=a>AUTO</th><th>Original s</th><th>AUTO s</th><th>Elapsed</th><th>Relay changes<br>orig / AUTO</th><th>Original outcome</th><th>AUTO outcome</th></tr></thead><tbody id=rows></tbody></table></div>
<p>Original timing begins when both TUNE and PTT are present and ends at state exit. AUTO timing begins at the key request and includes journal commit for saved matches. Original counts expander changes during drive. AUTO counts during the entire cycle. Neither count measures contact wear. Results at 5 W describe these models only. See the accompanying report for route retries and detector differences.</p>
<script>
const data=DATA_HERE, el=id=>document.getElementById(id), uniq=k=>[...new Set(data.map(r=>r[k]))];
for(let name of uniq('build'))el('build').add(new Option(name,name));
el('band').add(new Option('All bands','all'));
for(let m of uniq('metres').sort((a,b)=>b-a))el('band').add(new Option(m+' m',m));
const ok=(r,k)=>['saved','matched','completed'].includes(r[k])&&!!r[k+'_final'];
const both=r=>ok(r,'stock')&&ok(r,'auto');
function mid(rs,k,scale=1){
 const a=rs.map(r=>+r[k]/scale).sort((x,y)=>x-y),n=a.length;
 return n?((a[Math.floor(n/2)]+a[Math.floor((n-1)/2)])/2).toFixed(scale===1000?4:3):'—';
}
function show(){
 const view=el('filter').value, m=el('band').value;
 const rs=data.filter(r=>r.build===el('build').value&&(m==='all'||r.metres===m)&&
 (view==='all'||view==='both'&&both(r)||view==='one'&&ok(r,'auto')!==ok(r,'stock')||view==='slow'&&+r.stock_ms>10000)).sort((x,y)=>x.khz-y.khz);
 const pairs=rs.filter(both), max=Math.max(1,...rs.flatMap(r=>[+r.stock_ms,+r.auto_ms]));
 el('metrics').innerHTML=[['Selected pairs',rs.length],['Both completed',pairs.length],['Median SWR',mid(pairs,'stock_final')+' / '+mid(pairs,'auto_final')],['Median seconds',mid(pairs,'stock_ms',1000)+' / '+mid(pairs,'auto_ms',1000)]].map(([k,v])=>'<article>'+k+'<b>'+v+'</b></article>').join('');
 el('rows').replaceChildren();
 for(let r of rs){
 const row=el('rows').insertRow(),cell=(v,c='')=>{let x=row.insertCell(); x.textContent=v; x.className=c;return x};
 cell(r.khz+(r.group==='extended'?' *':''));cell((+r.bare).toFixed(2));
 for(let k of ['stock','auto'])cell(ok(r,k)?(+r[k+'_final']).toFixed(3):'—',k[0]);
 for(let k of ['stock','auto'])cell(r[k+'_ms']?(r[k+'_ms']/1000).toFixed(4):'—',k[0]);
 const chart=cell('');
 for(let k of ['stock','auto']){
 let t=document.createElement('span'),i=document.createElement('i'); t.className='track';i.style.background=k==='stock'?'#ffbd68':'#63dfc2';i.style.width=100*r[k+'_ms']/max+'%';t.append(i);chart.append(t)}
 cell((r.stock_transitions||'—')+' / '+(r.auto_transitions||'—'));cell(r.stock+(r.stock_preload?' †':''));cell(r.auto);
 }}
document.querySelectorAll('select').forEach(s=>s.onchange=show);show()
</script></html>"""


if __name__=='__main__':
    render(*sys.argv[1:])
