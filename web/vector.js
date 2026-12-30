"use strict";
// This view never reads LCD pixels. The guest publishes numeric state and
// maintains a separate character buffer for menu labels and instructions.
function vectorPanel(canvas,s,enabled,negative,layout="modern"){
  let svg=canvas.vector;
  const v=s?.operating;
  const visible=!!(enabled&&s?.live&&v);
  canvas.hidden=visible;
  if(svg)svg.toggleAttribute("hidden",!visible);
  if(svg&&(!visible||v.mode!==4||svg.tuneBoard!==s.audio?.board))svg.lastTune=null;
  if(!visible)return;
  const ns="http://www.w3.org/2000/svg";
  const node=(tag,attrs)=>{
    const n=document.createElementNS(ns,tag);
    for(const [key,value] of Object.entries(attrs))n.setAttribute(key,value);
    return n;
  };
  if(!svg){
    svg=canvas.vector=node("svg",{id:canvas.id+"Vector",viewBox:"0 0 960 256",role:"img",class:"vectorPanel"});
    canvas.after(svg);
    if(canvas.id==="lcd")svg.addEventListener("click",()=>$("lcdZoom").click());
  }
  svg.removeAttribute("hidden");
  const lines=s.lines.map(x=>x.trim());
  const fault=v.faults||v.trips||v.mode===6;
  const rfWarning=v.faults===1032&&!v.trips?"HIGH SWR":v.faults===8&&v.trips===1?"OVERDRIVE":"";
  const menu=v.mode===8&&!fault;
  const mode=rfWarning?rfWarning:fault?"FAULT":v.monitor&&!menu?"RX MONITOR":
    ["STARTING","STANDBY","OPERATE","TRANSMIT","TUNING","OFF","FAULT","HOLD","SET / CAT","BYPASS"][v.mode]||"UNKNOWN";
  const key=JSON.stringify([layout,negative,mode,s.ptt,...Object.keys(v).filter(k=>k!=="ms").map(k=>v[k]),lines]);
  if(svg.signature===key)return;
  svg.signature=key;
  const bg=negative?"#e9f8fa":"#061d28",ink=negative?"#062433":"#effdff";
  const accent=negative?"#00665f":"#62f6da",muted=negative?"#315563":"#a3c7d3";
  const rule=negative?"#bedadd":"#214451",warn=negative?"#9b310d":"#ffb676";
  const fragment=document.createDocumentFragment();
  function rect(x,y,width,height,fill,rx=0){
    fragment.append(node("rect",{x,y,width,height,fill,rx}));
  }
  function text(x,y,value,size,fill=ink,weight=600,anchor="start",limit=0){
    const el=node("text",{x,y,fill,"font-size":size,"font-weight":weight,"text-anchor":anchor});
    el.textContent=value;
    fragment.append(el);
    if(limit)fit.push([el,limit]);
  }
  const fit=[];
  const num=(n,div=1,places=0)=>n==null?"—":(n/div).toFixed(places);
  const freq=v.frequency?(v.frequency/1e6).toFixed(6).replace(/(\d{3})$/," $1"):"—";
  const power=["LOW","MID","MAX"][v.power]||"—";
  const band=["—","160 m","80 m","60 m","40 m","30 m","20 m","17 m","15 m","12 m","10 m","6 m"][v.band]||"—";
  const badge=fault||v.mode===7?warn:accent;
  rect(0,0,960,256,bg);
  rect(18,12,196,38,badge,7);
  text(116,39,mode,25,bg,800,"middle",182);
  const ptt=["PTT IDLE","PTT 1","PTT 2","DUAL PTT"][s.ptt]||"PTT —";
  text(247,40,"IN "+(v.input||"—"),26);
  text(351,40,"ANT "+(v.antenna||"—"),26);
  text(492,40,"BANK "+(["A","B"][v.bank]||"—"),26);
  text(658,40,power,26,accent);
  text(938,40,ptt,25,s.ptt?warn:muted,700,"end");
  rect(20,61,920,2,rule);
  if(!fault && v.derate && v.mode===7){
    text(40,121,v.derate===1?"STEADY POWER LIMIT":"TEMPERATURE LIMIT",40,warn);
    text(40,177,"Release PTT and RF",36,ink);
    text(40,224,"Lower power pending",30,muted);
    return;
  }
  if(!fault && v.mode===4){
    // Keep the latest valid CPU1 bridge reading visible between RF pulses.
    svg.tuneBoard=s.audio?.board;
    if(v.swrAtu!=null)svg.lastTune=v.swrAtu;
    text(28,100,"ATU SWR",25,muted);
    text(25,196,num(svg.lastTune,100,2),100,accent,700,"start",410);
    text(510,116,"ANT SWR",26,muted);
    text(926,116,num(v.swrAnt,100,2),36,ink,700,"end");
    text(510,176,"L "+num(v.ind)+"    C "+num(v.cap),34,ink);
    text(510,230,v.watts?"PROBE "+num(v.watts)+" W":"BETWEEN PULSES",24,muted);
  }else if(rfWarning || (layout==="modern" && v.page===0 && !menu && !fault &&
                   !v.monitor && v.mode!==4 && v.mode!==5 && !lines.includes("MANUAL / TUNE SAVE"))){
    const max=v.mode===9||v.mode===1?100:[0,2000,1300,1500,1500,1000][s.family]||1500;
    const patternId=canvas.id+"Track";
    const defs=node("defs",{});
    const track=node("g",{id:patternId,fill:muted});
    for(let y=0;y<5;y++)for(let x=0;x<4;x++)
      track.append(node("rect",{x:x*8,y:y*7,width:4,height:3}));
    defs.append(track);
    fragment.append(defs);
    function bar(y,label,value,fraction,color){
      text(22,y,label,30,muted);
      const filled=Math.round(14*Math.min(1,Math.max(0,fraction)));
      for(let i=0;i<14;i++){
        const x=187+i*36;
        if(i<filled)rect(x,y-28,28,31,color);
        else fragment.append(node("use",{href:"#"+patternId,x,y:y-28}));
      }
      text(938,y+2,value,44,color,700,"end",231);
    }
    bar(104,v.mode===9?"BYPASS":"POWER",num(v.watts)+" W",v.watts/max,accent);
    bar(166,"ANT SWR",num(v.swrAnt,100,2),(v.swrAnt-100)/200,rfWarning||v.swrAnt>200?warn:accent);
    for(const [i,anchor] of ["start","middle","end"].entries()){
      text(187+i*248,125,String(i*max/2),17,muted,600,anchor);
      text(187+i*248,188,(1+i).toFixed(1),17,muted,600,anchor);
    }
    rect(20,196,920,2,rule);
    text(22,235,rfWarning?"PA OFF  /  RELEASE RF":freq+" MHz",30,rfWarning?warn:ink,650,"start",360);
    text(406,235,"ATU SWR  "+num(v.swrAtu,100,2),26,muted);
    text(938,235,num(v.temperature)+" °C",27,ink,600,"end");
  }else if(menu||fault||v.mode===5||v.monitor){
    const rows=lines.filter(t=>t&&!/^PTT /.test(t));
    if(fault){
      text(22,104,"PROTECTION   /   0x"+(v.faults||0).toString(16).toUpperCase()+"     TRIP   /   0x"+(v.trips||0).toString(16).toUpperCase(),31,warn);
      rows.slice(0,3).forEach((line,i)=>text(22,149+i*43,line,32,ink,600,"start",914));
    }else if(menu&&rows.length<=4){
      text(22,101,rows[0]||"SETTINGS",26,muted,650,"start",914);
      text(22,166,rows[1]||"—",48,ink,700,"start",450);
      text(938,166,rows[2]||"",48,accent,750,"end",425);
      rect(20,195,920,2,rule);
      text(22,235,rows[3]||"",26,muted,600,"start",914);
    }else{
      const step=176/Math.max(4,rows.length);
      rows.forEach((line,i)=>text(22,68+step*(i+.8),line,Math.min(33,step*.8),i===0?accent:ink,600,"start",914));
    }
  }else{
    const notice=lines.find(t=>/SAVE|CHECK SETTINGS|NO VALID ROUTE|PTT CONFLICT|PA INHIBITED|SHUTDOWN/.test(t)&&t!=="STANDBY / PA INHIBITED");
    if(layout==="classic"){
      const cells=[
        ["BAND",band],["POWER",num(v.watts)+" W"],["ANT SWR",num(v.swrAnt,100,2)],
        ["ATU SWR",num(v.swrAtu,100,2)],["TEMP",num(v.temperature)+" °C"]
      ];
      text(20,124,freq+" MHz",48,ink,700,"start",500);
      text(938,121,notice||("L "+num(v.ind)+"    C "+num(v.cap)),28,notice?warn:accent,650,"end",394);
      cells.forEach(([label,value],i)=>{
        const x=20+185*i;
        rect(x,148,179,34,rule);
        text(x+90,173,label,22,muted,700,"middle");
        text(x+90,228,value,35,ink,700,"middle",170);
      });
    }else if(layout==="large"){
      text(22,107,notice||band,28,notice?warn:muted,600,"start",500);
      text(938,107,"ANT SWR  "+num(v.swrAnt,100,2),28,accent,700,"end");
      text(16,225,freq,108,ink,750,"start",555);
      text(580,225,"MHz",28,muted);
      text(937,225,num(v.watts)+" W",92,accent,750,"end",258);
    }else{
    text(22,100,notice||"FREQUENCY",23,notice?warn:muted,600,"start",343);
    text(479,100,band,27,accent,700,"end");
    text(19,171,freq,73,ink,700,"start",390);
    text(479,169,"MHz",26,muted,600,"end");
    rect(501,79,2,99,rule);
    const max=[0,2000,1300,1500,1500,1000][s.family]||1500;
    function meter(y,label,value,fraction,color){
      text(527,y,label,23,muted);
      text(938,y,value,30,color,700,"end");
      rect(527,y+11,411,10,rule,4);
      if(fraction>0)rect(527,y+11,411*Math.min(1,fraction),10,color,4);
    }
    meter(98,"OUTPUT",num(v.watts)+" W",v.watts/max,accent);
    meter(155,"ANT SWR",num(v.swrAnt,100,2),(v.swrAnt-100)/200,v.swrAnt>=200?warn:accent);
    rect(20,194,920,2,rule);
    text(22,235,num(v.volts,10,1)+" V",29);
    text(154,235,num(v.amps,10,1)+" A",29);
    text(284,235,num(v.temperature)+" °C",29);
    text(410,235,v.atu?"ATU ON":"BYPASS",25,accent);
    text(554,235,"L "+num(v.ind)+"   C "+num(v.cap),25,ink,600,"start",193);
    text(938,235,"SWR "+num(v.swrAtu,100,2),25,muted,600,"end");
    }
  }
  svg.replaceChildren(fragment);
  for(const [el,max] of fit){
    const width=el.getComputedTextLength();
    if(width>max)el.setAttribute("font-size",Math.floor(+el.getAttribute("font-size")*max/width));
  }
  svg.setAttribute("aria-label",Array.from(svg.querySelectorAll("text"),t=>t.textContent).join(" · "));
}
