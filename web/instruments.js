"use strict";
const instruments=(()=>{
  let generation,held=0,until=0,prior=0,quantity;
  let popup,origin,ready=false,requested=-Infinity,previous;
  const el=id=>document.getElementById(id);
  const dot=(angle,r)=>[170+r*Math.sin(angle),209-r*Math.cos(angle)];
  const angle=f=>1.66*(Math.max(0,Math.min(1,f))-.5);
  const line=(a,b,color,width)=>'<line x1="'+a[0]+'" y1="'+a[1]+'" x2="'+b[0]+'" y2="'+b[1]+'" stroke="'+color+'" stroke-width="'+width+'"/>';
  const label=(p,t,size)=>'<text x="'+p[0]+'" y="'+p[1]+'" font-size="'+size+'" text-anchor="middle" fill="currentColor">'+t+'</text>';
  function meter(s){
    const now=s?.ms||0,q=el("quantity").value;
    if(q!==quantity){held=0;until=0;quantity=q}
    const ratio=q==="swr";
    const v=!s?.live?null:ratio?s.swr:q==="peak"?s.peak:s.mean;
    const min=ratio?1:0,max=ratio?5:[0,2000,1300,1500,1500,1000][s?.family]||1500;
    const f=v==null?0:Math.min(1,Math.max(0,(v-min)/(max-min)));
    if(f>=held){held=f;until=now+1000}
    else held=Math.max(f,held-Math.max(0,now-Math.max(prior,until))/1800);
    prior=now;
    let html="";
    for(let i=0;i<=20;i++){
      const a=angle(i/20);
      html+=line(dot(a,166),dot(a,i%5?160:151),ratio&&i>=10?"#ffb676":"#9bbec9",2);
      if(!(i%5))html+=label(dot(a,183),min+(max-min)*i/20,13);
    }
    if(held)html+=line(dot(angle(held),168),dot(angle(held),146),"#ffb676",4);
    if(v!=null)html+=line(dot(angle(f),155),dot(angle(f),96),"#62f6da",4);
    el("gauge").innerHTML=html+label([170,139],v==null?"—":ratio?v.toFixed(2)+" : 1":v.toFixed(1)+" W",23);
  }
  el("bridge").onchange=()=>{
    const mode=el("bridge").value;
    command("bridge",{trim:mode!=="unity",response:["trim","unity"].includes(mode)?"ideal":mode});
  };
  function stockPlot(t){
    const p=t.points,last=p.at(-1);
    el("pulseCount").textContent=last?(t.active?"Live":"Last search"):"";
    el("history").setAttribute("aria-label","Stock SWR over time, network, fast tuner and mean meter");
    const fmt=x=>x==null?"-":x.toFixed(2);
    el("match").textContent=last?
      "L "+last[1]+" / C "+last[2]+"   Network "+fmt(last[4])+"   Fast "+fmt(last[5])+"   Meter "+fmt(last[6]):
      "Press TUNE and supply RF to compare the relay network with CPU1 readings.";
    if(!last){el("history").innerHTML="";return}
    const top=Math.max(2,...p.flatMap(r=>r.slice(4).filter(x=>x!=null)));
    let html="";
    for(let i=0;i<=2;i++)html+=line([51,118-46*i],[327,118-46*i],"#315563",1)+label([25,123-46*i],(1+(top-1)*i/2).toFixed(1),13);
    ["Network","Fast","Meter"].forEach((title,j)=>{
      const color=["#62f6da","#ffb676","#bd9cff"][j];
      html+=line([28+106*j,9],[45+106*j,9],color,3)+label([77+106*j,13],title,12);
      let path="";
      for(const r of p){
        const v=r[j+4];
        if(v==null){path+=" ";continue}
        const x=52+274*(r[0]-p[0][0])/Math.max(1,last[0]-p[0][0]);
        path+=(!path||path.endsWith(" ")?"M":"L")+x.toFixed(1)+","+(118-92*(v-1)/(top-1)).toFixed(1);
      }
      if(path.trim())html+='<path d="'+path+'" fill="none" stroke="'+color+'" stroke-width="2"/>';
    });
    el("history").innerHTML=html+label([184,144],"Last "+((last[0]-p[0][0])/1000).toFixed(2)+" simulated seconds",12);
  }
  function plot(t,s){
    el("stockTrim").hidden=!s?.stockSWR;
    if(s?.stockSWR){
      el("bridge").disabled=!!(s.enabled||s.ptt);
      el("bridge").value=!s.stockSWR.trim?"unity":
        (s.stockSWR.response && s.stockSWR.response!=="ideal"?s.stockSWR.response:"trim");
      return stockPlot(s.stockSWR);
    }
    el("history").setAttribute("aria-label","SWR by tune pulse");
    const points=t?.points||[],best=t?.best;
    el("pulseCount").textContent=t?t.count+" pulses":"";
    const show=p=>"L "+p[1]+" · C "+p[2]+" · side "+(p[3]??"bypass")+" · "+(p[4]?.toFixed(2)??"—");
    el("match").textContent=points.length?"Latest "+show(points.at(-1))+" / Best "+show(best||points.at(-1)):
      t?"Press TUNE to record simulated network SWR.":"Requires both AUTO processors.";
    const top=Math.max(2,...points.map(p=>p[4]));
    let html="";
    for(let i=0;i<=2;i++)html+=line([51,124-52*i],[327,124-52*i],"#315563",1)+label([25,129-52*i],(1+(top-1)*i/2).toFixed(1),13);
    const xy=points.map((p,i)=>[52+274*i/Math.max(1,points.length-1),124-104*(p[4]-1)/(top-1)]);
    for(let i=0;i<points.length;i++){
      if(points[i][4]==null)continue;
      if(i&&points[i-1][4]!=null)html+=line(xy[i-1],xy[i],"#62f6da",2);
      html+='<circle cx="'+xy[i][0]+'" cy="'+xy[i][1]+'" r="3" fill="'+(points[i][0]===best?.[0]?"#ffb676":"#62f6da")+'"/>';
    }
    el("history").innerHTML=html+label([184,144],points.length?"Pulse "+points[0][0]+" – "+t.count:"SWR by pulse",12);
  }
  let locked=false;
  for(const b of el("editKeys").children)b.onclick=()=>{
    if(locked)return;
    locked=true;
    command("key",{key:+b.value});
  };
  function settings(s){
    const rows=s?.lines.map(t=>t.trim())||[],stage=rows[0]||"";
    const menu=s?.operating?.mode===8,review=menu&&stage.startsWith("SAVE?");
    const editable=s?.tuning&&s.live&&s.running&&!s.enabled&&!s.ptt&&(menu||s.operating?.mode===1);
    if(!s?.pending)locked=false;
    el("setting").textContent=menu?rows.slice(0,3).join(" · "):editable?"Select SET or CAT.":"Run AUTO in standby with RF and PTT off.";
    el("enterSetting").textContent=!menu?"SET":review?"Confirm save":stage.startsWith("EDIT")?"Review":"Edit";
    for(const b of el("editKeys").children)b.disabled=!editable||locked||
        (menu?b.value==="14"||review&&["15","16"].includes(b.value):!["14","17"].includes(b.value));
  }
  el("sendPanel").onclick=()=>{
    if(popup&&!popup.closed){popup.close();return}
    if(!el("dashPort").reportValidity()||!el("dashPort").value)return;
    origin="http://127.0.0.1:"+Number(el("dashPort").value);
    ready=false;previous=null;requested=-Infinity;
    popup=window.open(origin+"/panel.html#"+encodeURIComponent(location.origin),"_blank","popup,width=1040,height=440");
    el("linkInfo").textContent=popup?"Waiting for SPE-dash…":"Allow this popup to view telemetry.";
  };
  window.addEventListener("message",e=>{
    if(popup&&e.source===popup&&e.origin===origin&&e.data==="panel-ready")ready=true;
  });
  function link(s){
    const connected=popup&&!popup.closed;
    const ok=s?.live&&s.tuning&&s.bench.lines[0]&&s.bench.lines[1];
    el("sendPanel").disabled=!connected&&!ok;
    el("sendPanel").textContent=connected?"Close panel":"Open live panel";
    if(!connected){
      if(popup)el("linkInfo").textContent="";
      popup=null;
      return;
    }
    if(!ready)return;
    el("linkInfo").textContent=!ok?"Requires AUTO and open USB.":s.running?"Streaming virtual UART · read only":"Paused";
    if(!ok||!s.running)return;
    if(s.sp&&previous!==s.sp){
      popup.postMessage({sp:s.sp,family:s.family},origin);
      previous=s.sp;
    }
    if(s.ms-requested>=250){requested=s.ms;command("read_panel")}
  }
  el("quantity").onchange=()=>meter(last);
  return s=>{
    if(generation!==s?.audio.board){
      generation=s?.audio.board;held=prior=until=0;requested=-Infinity;previous=null;locked=false;
    }
    meter(s);plot(s?.tuning,s);settings(s);link(s);
  };
})();
