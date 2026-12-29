"""Rebuild the offline carrier viewer and per-build summary from captured data."""
from pathlib import Path
import csv,json
from collections import defaultdict
root=Path(__file__).resolve().parents[1]
folder=root/'evidence'

def groups(name):
    result=defaultdict(list)
    with (folder/('carrier-'+name+'.csv')).open(encoding='utf8') as f:
        for r in csv.DictReader(f):
            result[r['build']].append(r)
    assert len(result)==37,(name,len(result))
    return result

def first(rows,test,key='temp'):
    return next((v[key] for v in rows if test(v)),'')

def level(n,k):
    return (['HALF','FULL'] if n.endswith('pk5') else ['LOW','MID','MAX'])[int(k)]

def series(n,rows):
    return [[int(r['ms']),float(r['watts']),float(r['temp']),int(r['a']),int(r['b']),
             level(n,r['level']),int(r['op'])] for r in rows]

def build():
    normal,heat,ramp,hold,auto,light=map(groups,['normal','heat','ramp','hold','auto','light'])
    mean,onset=map(groups,['mean','onset'])
    with (folder/'carrier-gaps.csv').open() as f:
        gaps=list(csv.DictReader(f))
    assert len(gaps)==840
    for g in gaps:
        start=int(g['initial'])
        assert int(g['at_original_deadline'])==start-(g['event']=='control')
        assert int(g['at_new_deadline'])==start-1
    records=[]
    data={}
    for n in sorted(normal,key=lambda s:(s[-1],s[6:8],s[3:5],s[:2],s)):
        a=[r for r in ramp[n] if r['direction']=='up']
        assert a[0]['operate']=='1' and float(a[0]['watts'])>0
        reading=mean[n][0]
        threshold=next((g for g in gaps if g['build']==n and g['initial']=='2'
                        and g['selector_code']==reading['code']),{})
        assert bool(threshold)==(not n.endswith('pk5'))
        assert len(hold[n])==22 and len(ramp[n])==93
        assert len(light[n])==len(auto[n])==21
        assert light[n][15]['mode']=='3' and light[n][16]['mode']=='6'
        assert hold[n][-1]['operate']=='0' and hold[n][-1]['live']=='1'
        entry=dict(build=n,selector=reading['code'],highest_mean_dW=reading['mean_dW'],
            highest_limit_dW=threshold.get('first_dW',''),highest_timer_ticks=threshold.get('first_tick',''),
            auto_high_cpu1_first_fault=onset[n][-1]['cpu1'],auto_high_cpu2_first_fault=onset[n][-1]['cpu2'],
            ramp_first_reduction_C=first(a,lambda r:r['level']!=a[0]['level']),
            ramp_standby_C=first(a,lambda r:r['operate']=='0'),
            hold_standby_C=first(hold[n],lambda r:r['operate']=='0'),
            hold_final_operate=hold[n][-1]['operate'],hold_final_live=hold[n][-1]['live'],
            auto_high_peak_W=max(float(r['watts']) for r in auto[n] if r['stage']=='TX'),
            auto_high_end_mode=[r['mode'] for r in auto[n] if r['stage']=='TX'][-1],
            auto_light_first_inhibit_C=first(light[n],lambda r:r['stage']=='step' and r['op']=='0'),
            auto_light_cool_mode=light[n][-1]['mode'])
        data[n]={}
        for k in ('01' if n.endswith('pk5') else '012'):
            tag=level(n,k)
            data[n][tag]={}
            item=dict(entry,start=tag)
            for prefix,src in [('normal',normal),('heat',heat)]:
                rows=[r for r in src[n] if r['start']==k]
                assert rows[0]['level']==k and rows[-1]['ms'] in ('20000','90000')
                assert max(float(v['watts']) for v in rows)>0
                data[n][tag][prefix]=series(n,rows)
                text=' '.join(r['lcd'] for r in rows)
                info=dict(duration_ms=rows[-1]['ms'],peak_W=max(float(v['watts']) for v in rows),
                          peak_C=max(float(v['temp']) for v in rows),end_C=rows[-1]['temp'],
                          peak_A_rpm=max(int(v['a']) for v in rows),peak_B_rpm=max(int(v['b']) for v in rows),
                          first_drop_ms=first(rows,lambda r:r['level']!=k,'ms'),
                          first_standby_ms=first(rows,lambda r:r['op']=='0','ms'),
                          last_level=level(n,rows[-1]['level']),last_op=rows[-1]['op'],
                          warnings=' '.join(w for w in ('STEADY','INTERNAL','EXCESS','CURRENT','DUTY','FAN') if w in text))
                item.update({prefix+'_'+key:v for key,v in info.items()})
            if k=='2':
                predicted=int(reading['mean_dW'])>=int(threshold['first_dW']) and int(threshold['first_tick'])<20000
                assert predicted==('STEADY' in item['normal_warnings']),n
            records.append(item)
    assert len(records)==110
    assert sum('STEADY' in v['normal_warnings'] for v in records)==21
    assert sum(v['heat_last_op']=='0' for v in records)==34
    with (folder/'carrier-summary.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=records[0],lineterminator='\n')
        w.writeheader()
        w.writerows(records)
    (root/'hardware'/'carrier-view.html').write_text(HTML.replace('TRACE_DATA',json.dumps(data,separators=(',',':'))),encoding='utf8')

HTML="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Startup Lab · Carrier traces</title>
<style>
body{font:16px/1.5 system-ui;background:#0e1923;color:#eaf3fa;max-width:990px;margin:3vw auto;padding:0 16px}
h1{font-size:clamp(20px,4vw,34px);margin:0}p,small{color:#b2c7d9}
header{display:flex;flex-wrap:wrap;gap:12px}select,output{background:#1a2b39;border:1px solid #40566b;border-radius:5px;color:inherit;font:inherit;padding:8px}
output{display:block;font-variant-numeric:tabular-nums}input{width:100%;accent-color:#eeb561}
svg{width:100%;display:block;touch-action:pan-y}text{font:15px system-ui;fill:#cfdeeb}
</style><small>SPE STARTUP LAB &nbsp; / &nbsp; STOCK FIRMWARE</small><h1>Continuous carrier at 7.140 MHz</h1>
<p>50 Ω · ANT1 · simulated readings only. The thermal stress run changes both gain and heat response. Firmware timers run at their usual rate.</p>
<header><select id=build aria-label="Firmware"></select><select id=power aria-label="Initial output"></select><select id=run aria-label="Fixture"><option value=normal>Normal thermal response</option><option value=heat>25× thermal stress</option></select></header>
<p id=fixture></p><output id=readout></output>
<svg viewBox="0 0 900 465" id=plot role=img aria-label="Forward power, temperature and fan speed over time"></svg>
<input id=cursor type=range min=0 value=0 aria-label="Time sample"><small>Drag the slider or point to the traces. Vertical lines mark the first sample with a changed power setting or OPERATE indication. Fan A is cyan and B is amber. Coincident traces overlap.</small>
<script>
const data=TRACE_DATA;
const el=id=>document.getElementById(id),build=el('build'),power=el('power'),run=el('run'),plot=el('plot'),cursor=el('cursor');
let samples,x;
function show(){
 const [ms,w,t,a,b,level,op]=samples[+cursor.value];
 el('readout').textContent=[(ms/1000).toFixed(2)+' s',level,op?'OPERATE':'STANDBY',w+' W',t+' °C','A '+a+' rpm','B '+b+' rpm'].join('   ·   ');
 el('marker').setAttribute('transform','translate('+x(ms)+' 0)');
}
function draw(){
 samples=data[build.value][power.value][run.value];
 const end=samples.at(-1)[0];
 x=ms=>88+792*ms/end;
 el('fixture').textContent=run.value==='heat'?'15 W drive · 23 dB synthetic gain · thermal and sensor time ×25':(build.value.endsWith('pk2')?'15':'60')+' W drive · default model gain · normal thermal and sensor time';
 let s='';
 for(const [y,max,unit,series] of [[24,2000,'W',[1]],[170,150,'°C',[2]],[316,4000,'rpm',[3,4]]]){
  for(const f of [0,.5,1]){
   const h=y+106*(1-f);
   s+='<path stroke="#324554" d="M88 '+h+'h792"/><text text-anchor="end" x="80" y="'+(h+5)+'">'+max*f+(f===1?' '+unit:'')+'</text>';
  }
  for(const i of series)s+='<polyline fill="none" stroke-width="2.4" stroke="'+['','#87e1ad','#f59d86','#63d8ee','#efbe67'][i]+'" points="'+samples.map(v=>x(v[0])+','+(y+106*(1-v[i]/max))).join(' ')+'"/>';
 }
 for(let i=0;i<=5;i++)s+='<text x="'+x(end*i/5)+'" y="450" text-anchor="middle">'+end*i/5000+'s</text>';
 samples.forEach((v,i)=>{if(i&&(v[5]!==samples[i-1][5]||v[6]!==samples[i-1][6]))s+='<path stroke="#fdd67f" stroke-dasharray="5 4" d="M'+x(v[0])+' 20v405"/>'});
 plot.innerHTML=s+'<path id="marker" stroke="white" d="M0 20v405"/>';
 cursor.max=samples.length-1;cursor.value=cursor.max;show();
}
function choose(){
 power.replaceChildren(...Object.keys(data[build.value]).reverse().map(k=>new Option(k,k)));draw();
}
for(const name of Object.keys(data))build.add(new Option(name,name));
build.value='08_06_26_A_V3.pk2';build.onchange=choose;power.onchange=run.onchange=draw;cursor.oninput=show;
plot.onpointermove=e=>{
 const px=(e.clientX-plot.getBoundingClientRect().left)*900/plot.getBoundingClientRect().width;
 cursor.value=samples.reduce((best,v,i)=>Math.abs(x(v[0])-px)<Math.abs(x(samples[best][0])-px)?i:best,0);show()
};
choose();
</script>"""
if __name__=='__main__':build()
