"use strict";
const $=id=>document.getElementById(id);
const token=location.hash.slice(1)||sessionStorage.labToken||"";
sessionStorage.labToken=token;
history.replaceState(null,"","/");
const headers={Authorization:"Bearer "+token,"X-Lab":crypto.randomUUID()};
const AUTO_PAIR=-1000, PICKUP_PAIR=-1001;
let pickupAvailable=false;
let bundle="",localStates=false;
let models=[],packages=[],files=[],current=-1,last=null,inverted=false,chain=Promise.resolve(),samples=[];
const loads=new Map();
function notice(text,error=false){
  $("notice").textContent=text;
  $("notice").classList.toggle("error",error);
}
async function request(data,file,side=0,off=false){
  const response=await fetch(file?"/upload":"/api",{method:"POST",
    headers:file?{...headers,"X-Power":off?"off":"on","X-CPU":String(side),"X-Target":side?"":stockTarget(),"X-Image":file.name.replace(/[^ -~]/g,"_")}:headers,
    body:file||JSON.stringify(data)});
  const result=await response.json();
  if(response.status===409){current=-1;options();render(null)}
  if(!response.ok) throw Error(result.error||"Server unavailable");
  if(window.captureAction)window.captureAction(data,result);
  return result;
}
function queue(fn){
  chain=chain.then(fn).catch(e=>{
    $("library").value=current;
    notice(e.message,true);
  });
  return chain;
}
function command(op,extra={}){
  return queue(async()=>{
    const state=await request({op,...extra});
    if(op==="restart") samples=[];
    if(op==="unload"){$("cutReport").hidden=true;files=[];current=-1;reset();options();showSlots({slots:[]})}
    render(state.name?state:null);
  });
}
const labels=["ON","INPUT","◀ BAND","BAND ▶","ANT","L −","L +","C −","C +","TUNE","OFF","PWR","DISP","OP","CAT","◀","▶","SET"];
const panelStyle=$("panelStyle");
panelStyle.value=localStorage.getItem("panel13")==="classic"?"classic":"silver";
panelStyle.onchange=()=>{
  localStorage.setItem("panel13",panelStyle.value);
  $("case").dataset.finish=panelStyle.value;
  lcd(last);
};
// A normal web click must not synthesize a long OFF contact.
let offHold=null;
function cancelOff(hint=false){
  if(!offHold)return;
  clearTimeout(offHold.timer);
  offHold.button.classList.remove("holdingOff");
  offHold=null;
  if(hint)notice("Hold OFF for one second, or select Long press and click OFF.");
}
window.addEventListener("blur",()=>cancelOff());
document.addEventListener("visibilitychange",()=>{if(document.hidden)cancelOff()});
function wireOff(button){
  button.title="Hold for one second to power down";
  button.setAttribute("aria-label","OFF - hold for one second");
  const begin=()=>{
    if(offHold||button.disabled||$("hold").checked||!last?.live)return;
    const board=last.audio.board;
    button.classList.add("holdingOff");
    offHold={board,button,timer:setTimeout(()=>{
      cancelOff();
      if(button.isConnected&&last?.live&&last.audio.board===board){
        notice("OFF sent to the virtual front panel.");
        command("key",{key:10,hold:1150});
      }
    },1000)};
  };
  button.onpointerdown=e=>{if(e.isPrimary&&e.button===0)begin()};
  button.onpointerup=e=>{if(e.isPrimary)cancelOff(true)};
  button.onpointerleave=button.onpointercancel=e=>{if(e.isPrimary)cancelOff()};
  button.oncontextmenu=e=>e.preventDefault();
  button.onblur=()=>cancelOff();
  button.onkeydown=e=>{
    if(e.key==="Escape")cancelOff();
    if(e.key!=="Enter"&&e.key!==" ")return;
    if(e.repeat){e.preventDefault();return}
    if(!$("hold").checked){e.preventDefault();begin()}
  };
  button.onkeyup=e=>{if(e.key==="Enter"||e.key===" ")cancelOff(true)};
  button.onclick=()=>{
    if($("hold").checked)command("key",{key:10,hold:3500});
  };
}
function face(id){
  cancelOff();
  $("panelChoice").hidden=id!==2;
  $("case").dataset.finish=panelStyle.value;
  $("case").dataset.family=id;
  $("name").textContent=id===4?"Expert 1.5K-FA":id===5?"Expert 1.0K-FA":"Expert "+models[id];
  $("mark").textContent=id===4||id===5?"TAURUS":"1.8 – 50 MHz   Solid State";
  const sub=$("case").querySelector(".sub");
  sub.replaceChildren(...(id===4||id===5?["1.8 – 50 MHz","Solid State","Linear Amplifier"]:["Fully Automatic","Linear Amplifier"]).map(text=>{
    const item=document.createElement("i");item.textContent=text;return item;
  }));
  const wide=id===1;
  function wing(side,keys,lights){
    const grid=document.createElement("div"),leds=document.createElement("div");
    grid.className="keys";leds.className="leds";
    for(const k of keys){
      const btn=document.createElement("button");
      btn.textContent=(wide&&({11:"POWER",12:"DISPLAY",13:"OPERATE",15:"◀ ▲",16:"▼ ▶"})[k])||labels[k];
      btn.dataset.key=k;
      btn.onclick=()=>{
        if(k===9&&last?.auto&&!last.bench?.mixed&&!last.enabled&&!last.ptt&&!last.sequencing){
          // Refresh the load before AUTO probes. Never key the generator here.
          const input=generatorInput();
          return queue(async()=>{
            if(!last?.live||last.enabled||last.ptt||last.sequencing)return;
            await request({...input,op:"signal",enabled:false,ptt:false});
            render(await request({op:"key",key:9,hold:$("hold").checked?3500:null}));
          });
        }
        if(k)return command("key",{key:k,hold:$("hold").checked?3500:null});
        if(!last?.live) return queue(async()=>{
          if(last && !last.live)render(await request({op:"restart"}));
        });
      };
      if(k===10)wireOff(btn);
      grid.append(btn);
    }
    for(const [mask,name] of lights){
      const lamp=document.createElement("span");
      lamp.dataset.mask=mask;lamp.textContent=name;leds.append(lamp);
    }
    if(wide){
      const title=document.createElement("i"),foot=document.createElement("div");
      title.textContent=side==="left"?"Fully Automatic":"Linear Amplifier";
      foot.className="wideFoot";
      if(side==="left"){
        const logo=document.createElement("b");
        logo.textContent="SPE";
        foot.append(logo,"Expert 2K-FA");
      }else foot.textContent="1.8 – 50 MHz     Solid State";
      grid.append(leds);
      $(side).replaceChildren(title,grid,foot);
    }else if(id===4){
      const title=document.createElement("i");
      title.textContent=side==="left"?"SPE":"Fully Automatic";
      const group=document.createElement("div");
      group.className="keyFrame";
      group.append(grid,leds);
      $(side).replaceChildren(title,group);
    }else $(side).replaceChildren(grid,leds);
  }
  wing("left",wide?[1,4,5,6,2,3,7,8,9]:[1,5,6,4,7,8,2,3,9],[[128,"AL"],[64,"TUNE"],[32,"SET"]]);
  wing("right",wide?[12,15,16,0,11,14,17,10,13]:[15,16,0,14,12,10,17,11,13],[[0,"ON"],[16,"OP"],[8,"TX"]]);
}
// Align the 240 x 64 dot matrix to whole physical pixels, even at fractional
// OS scaling. Leave the native framebuffer alone for LCD comparisons.
let savedView=localStorage.getItem("lcdView");
$("lcdView").value=["exact","smooth","vector"].includes(savedView)?savedView:"smooth";
// Integrate the original square cells over each physical display pixel.
// Adjacent lit cells contribute to the same coverage before blending once.
function squareLCD(ctx,bits,dot,x,y,colors,aa){
  const {width:w,height:h}=ctx.canvas;
  const cover=new Float32Array(w*h);
  const edge=aa?v=>v:Math.round;
  for(let row=0;row<64;row++){
    const top=edge(y+row*dot),bottom=edge(y+(row+1)*dot);
    for(let col=0;col<240;){
      if(!bits.charCodeAt(row*240+col)){col++;continue}
      const left=edge(x+col*dot);
      while(col<240&&bits.charCodeAt(row*240+col))col++;
      const right=edge(x+col*dot);
      for(let j=Math.max(0,Math.floor(top));j<bottom&&j<h;j++){
        const dy=Math.min(j+1,bottom)-Math.max(j,top);
        for(let i=Math.max(0,Math.floor(left));i<right&&i<w;i++)
          cover[j*w+i]+=dy*(Math.min(i+1,right)-Math.max(i,left));
      }
    }
  }
  const frame=ctx.createImageData(w,h),data=frame.data;
  const [bg,fg]=colors.map(c=>parseInt(c.slice(1),16));
  const r=bg>>16,g=bg>>8&255,b=bg&255;
  const dr=(fg>>16)-r,dg=(fg>>8&255)-g,db=(fg&255)-b;
  for(let i=0;i<cover.length;i++){
    const a=cover[i],p=4*i;
    data[p]=r+a*dr;data[p+1]=g+a*dg;data[p+2]=b+a*db;data[p+3]=255;
  }
  ctx.putImageData(frame,0,0);
  return frame;
}
$("antialias").checked=localStorage.getItem("lcdAA")!=="off";
$("antialias").onchange=()=>{
  localStorage.setItem("lcdAA",$("antialias").checked?"on":"off");
  for(const c of matrices)lcd(c.frame||null,c.id);
};
function sizeLCD(canvas){
  const box=canvas.parentElement;
  const css=getComputedStyle(box);
  // The bounding rectangle includes the metal trim. Reserve its actual
  // width on both sides before snapping the LCD to device pixels.
  const available=box.getBoundingClientRect().width-parseFloat(css.paddingLeft)-parseFloat(css.paddingRight)
    -parseFloat(css.borderLeftWidth)-parseFloat(css.borderRightWidth);
  if(available<=0)return;
  const ratio=window.devicePixelRatio||1;
  // Fit the backing store to integer CSS bounds as well as device pixels.
  // Leave the rounding remainder outside the visible matrix.
  const smooth=$("lcdView").value==="smooth"||canvas.id==="lcdLarge";
  const dot=smooth?Math.max(.25,(available*ratio-6)/240):Math.max(1,Math.floor((available*ratio-6)/240));
  canvas.style.imageRendering=smooth?"auto":"pixelated";
  const span=n=>{
    const start=Math.ceil((n*dot+4)/ratio);
    if(!smooth)for(let i=start;i<start+8;i++){
      if(Math.abs(i*ratio-Math.round(i*ratio))<1e-6)return i;
    }
    return start;
  };
  const w=smooth?Math.min(span(240),Math.floor(available-1/ratio)):span(240),h=span(64);
  const width=Math.round(w*ratio),height=Math.round(h*ratio);
  if(canvas.width!==width||canvas.height!==height||canvas.dot!==dot||canvas.smooth!==smooth){
    canvas.smooth=smooth;
    canvas.dot=dot;
    canvas.width=width;
    canvas.height=height;
    lcd(canvas.frame||null,canvas.id);
  }
  canvas.style.width=w+"px";
  canvas.style.height=h+"px";
  canvas.style.position="relative";
  canvas.style.left=canvas.style.top="0px";
  const bounds=canvas.getBoundingClientRect();
  const snap=v=>(Math.round(v*ratio)/ratio-v)+"px";
  canvas.style.left=snap(bounds.left);
  canvas.style.top=snap(bounds.top);
}
const matrices=["lcd","lcdA","lcdB","lcdLarge"].map($);
const lcdResize=new ResizeObserver(entries=>{
  for(const {target} of entries)sizeLCD(target.querySelector("canvas"));
});
for(const screen of matrices)lcdResize.observe(screen.parentElement);
function trackScale(){
  matrices.forEach(sizeLCD);
  matchMedia("(resolution: "+window.devicePixelRatio+"dppx)").addEventListener("change",trackScale,{once:true});
}
trackScale();
function syncDisplay(s){
  const select=$("lcdView"),option=select.querySelector('[value="vector"]');
  const stock=!!s && (!s.auto||s.bench?.mixed?.replacement===2);
  if(option.disabled===stock)return;
  option.disabled=stock;
  option.textContent=stock?"Vector requires AUTO CPU1":"Vector · AUTO";
  $("vectorLayout").disabled=stock;
  if(savedView==="vector"){
    select.value=stock?"smooth":"vector";
    for(const c of matrices)sizeLCD(c);
  }
}
function lcd(s,id="lcd"){
  if(id==="lcd" && $("lcdViewer").open)lcd(s,"lcdLarge");
  const canvas=$(id);
  canvas.frame=s;
  // Scale emitted light only. Contrast and the original LCD bitmap stay intact.
  const level=s?.live ? (s.backlight??16) : 16;
  canvas.style.filter=level===16?"":"brightness("+(0.35+0.65*level/16)+")";
  const vector=$("lcdView").value==="vector";
  vectorPanel(canvas,s,vector,inverted,$("vectorLayout").value);
  if(id==="lcd")$("viewNote").textContent=vector?
    (!s?"Load Experimental AUTO":!s.live?"Press ON for Vector":s.operating?"Vector active":
      "Waiting for CPU1 telemetry · LCD shown"):
    ($("vectorLayout").disabled&&savedView==="vector"?"Stock CPU1 · Smooth LCD":"");
  if(id==="lcd")$("antialias").disabled=canvas.hidden||!canvas.smooth;
  if(canvas.hidden)return;
  const ctx=$(id).getContext("2d");
  const dot=$(id).dot||1;
  const x=(canvas.width-240*dot)/2,y=(canvas.height-64*dot)/2;
  ctx.setTransform(dot,0,0,dot,Math.floor(x),Math.floor(y));
  const family=s?.family??+$("case").dataset.family;
  const colors=family===3?["#a5f7f8","#10242a"]:
    family!==2?["#93e6ef","#082737"]:
    panelStyle.value==="silver"?["#e2f3f5","#172127"]:["#abe8fc","#234b63"];
  if(inverted)colors.reverse();
  ctx.fillStyle=s&&!s.live?"#516065":colors[0];ctx.fillRect(-8,-8,256,80);
  ctx.fillStyle=colors[1];
  if(!s){
    ctx.font="bold 14px monospace";ctx.textAlign="center";
    ctx.fillText($("name").textContent,120,26);ctx.font="10px monospace";
    ctx.fillText("Load firmware to start",120,45);
  }else if(s.live){
    const bits=atob(s.lcd);
    if(canvas.smooth){
      const aa=$("antialias").checked;
      const cache=canvas.square;
      const key=[canvas.width,canvas.height,dot,...colors,aa].join("/");
      if(cache?.key===key && cache.lcd===s.lcd)ctx.putImageData(cache.frame,0,0);
      else canvas.square={key,lcd:s.lcd,frame:squareLCD(ctx,bits,dot,x,y,colors,aa)};
    }else{
      for(let i=0;i<bits.length;i++)if(bits.charCodeAt(i))ctx.fillRect(i%240,i/240|0,1,1);
    }
  }
  $(id).setAttribute("aria-label",s?s.lines.join(" "):"Load firmware to start");
}
function plot(){
  const ctx=$("plot").getContext("2d");
  ctx.clearRect(0,0,820,152);ctx.font="15px monospace";
  const top=Math.max(400,Math.ceil(Math.max(0,...samples)/400)*400);
  const scale=120/top;
  for(let w=0;w<=top;w+=top/4){
    const y=136-w*scale;
    ctx.fillStyle="#8ba4b3";ctx.fillText(w+" W",10,y+5);
    ctx.fillStyle="#293b46";ctx.fillRect(68,y,740,1);
  }
  ctx.beginPath();ctx.strokeStyle="#68edc7";ctx.lineWidth=3;
  samples.forEach((w,i)=>ctx.lineTo(808-(samples.length-i-1)*5,136-w*scale));
  ctx.stroke();
}
let txBusy=false;
const speedWindow=[];
function updateSpeed(s){
  const now=performance.now();
  const out=$("speed");
  if(!s?.running||!s.live||document.hidden||last?.audio?.board!==s.audio?.board||s.ms<last?.ms){
    speedWindow.length=0;
    out.textContent=s?.live&&!s.running?"Paused":"—";
  }
  if(!s?.running||!s.live||document.hidden)return;
  speedWindow.push([now,s.ms]);
  while(speedWindow.length>2&&speedWindow[1][0]<=now-3000)speedWindow.shift();
  const [start,ticks]=speedWindow[0];
  out.textContent=now-start>=500?((s.ms-ticks)/(now-start)).toFixed(2)+"× real time":"Measuring…";
}
$("paVersion").onchange=e=>command("region",{region:e.target.value});
function frameBench(){
  const lcd=$("lcd").hidden?$("lcdVector"):$("lcd");
  if(!lcd)return;
  const top=lcd.getBoundingClientRect().top;
  const button=$("transmit").getBoundingClientRect();
  const bottom=$("generator").getBoundingClientRect().bottom;
  const end=bottom-top+32<=innerHeight?bottom:button.bottom;
  if(end-top+20<=innerHeight && (top<10 || end>innerHeight-10))
    window.scrollBy(0,top<10?top-10:end-innerHeight+10);
}
// Preserve the tachometer order. Slow the animation by 60 to avoid strobing.
const fanPanel=(()=>{
  const grille=document.querySelector(".grille");
  const layer=document.createElement("div");
  layer.className="rotors";
  grille.append(layer);
  const blades=Array.from({length:7},(_,i)=>
    `<path transform="rotate(${i*360/7} 50 50)" d="M45 42 Q30 16 48 5 Q58 2 68 9 Q44 15 53 42Z"/>`).join("");
  const wheels=Array.from({length:4},()=>{
    const wheel=document.createElement("div");
    wheel.innerHTML=`<svg viewBox="0 0 100 100" aria-hidden="true">${blades}<circle cx="50" cy="50" r="12"/></svg>`;
    layer.append(wheel);
    return wheel.firstChild;
  });
  const tags=["A","B"].map(group=>{
    const tag=document.createElement("span");
    tag.className="fanSpeed";
    tag.title="Simulated fan pair "+group+" · rotation shown at 1/60 speed";
    grille.append(tag);
    return tag;
  });
  const angles=[0,0,0,0];
  let stamp,board;
  return s=>{
    const rpm=s?.bench?.fan||[],live=!!s?.live&&rpm.length===4;
    const dt=board===s?.audio?.board?Math.max(0,(s?.ms||0)-(stamp||0)):0;
    board=s?.audio?.board;
    stamp=s?.ms;
    for(const [i,w] of wheels.entries()){
      const speed=live?rpm[i]:0;
      if(speed&&dt)angles[i]+=dt*speed/10000;
      w.style.transitionDuration=s?.running&&speed?"90ms":"0ms";
      w.style.transform="rotate("+angles[i]+"deg)";
      w.classList.toggle("spinning",speed>0);
    }
    tags.forEach((tag,i)=>{
      tag.hidden=!live;
      if(!live)return;
      const [a,b]=rpm.slice(2*i,2*i+2);
      const text=(i?"B":"A")+" · "+(!a&&!b?"OFF":(s.auto?"≈":"")+(a===b?a:a+"/"+b)+" RPM");
      if(tag.textContent!==text)tag.textContent=text;
      tag.classList.toggle("active",!!(a||b));
    });
  };
})();
function render(s){
  if(offHold&&(!s?.live||s.audio.board!==offHold.board))cancelOff();
  fanPanel(s);
  $("feedback").textContent=s?.inputW!=null&&s.live?
    "Input "+s.inputW.toFixed(2)+" W · ALC "+s.alcV.toFixed(2)+" V"+(s.bench?.peer?.[2]===1023?" · Current ADC at full scale":s.clipped||s.adc?.includes(1023)?" · RF ADC at full scale":""):"Exciter off";
  $("tripLog").hidden=!s?.protection;
  $("tripEvents").textContent=s?.protection?.events.map(e=>
    [e.ms+" ms",e.source,e.severity,e.repeated?"repeated":"",e.duration==null?"active":e.duration+" ms",e.mode].filter(Boolean).join(" · ")
  ).join("\n")||"No events";
  const pa=$("paVersion"),versions=Object.entries(s?.paVersions||{});
  $("paChoice").hidden=!versions.length;
  pa.disabled=!!s?.live||versions.length<2;
  const signature=JSON.stringify(versions);
  if(pa.dataset.versions!==signature){
    pa.dataset.versions=signature;
    pa.replaceChildren(...versions.map(([key,db])=>new Option(key+" · "+db+" dB",key)));
  }
  if(s?.paVersion)pa.value=s.paVersion;
  if(typeof panelAudio!=="undefined")panelAudio.update(s?.audio,s);
  if(typeof instruments!=="undefined")instruments(s);
  updateSpeed(s);
  pickupReadout(s);
  $("sequenceRow").hidden=!s?.auto||!!s?.bench?.mixed;
  const sending=!!(s?.pickup?.active||s?.enabled||s?.ptt||s?.sequencing);
  const tx=$("transmit");
  tx.disabled=!s?.live||txBusy||loadingSweep;
  tx.classList.toggle("danger",sending);
  tx.classList.toggle("primary",!sending);
  tx.setAttribute("aria-pressed",String(sending));
  tx.textContent=s?.pickup?.active?"Stop RF":sending?"Release":"Transmit";
  if(s?.live && last && !last.live){
    notice(s.active.join(" + ")+" · Powered on");
    requestAnimationFrame(frameBench);
  }
  if(last?.audio?.board!==s?.audio?.board)$("stateResult").textContent="";
  $("localStates").hidden=!localStates||!s||s.auto;
  $("loadState").disabled=!!(s?.ptt||s?.enabled||s?.pending);
  $("saveState").disabled=!s?.live||$("loadState").disabled;
  last=s;
  syncDisplay(s);
  const live=s?.live;
  const crossed=s?.wiring&&s.active.some(n=>n!==s.name);
  $("targetInfo").hidden=!crossed;
  if(crossed)$("targetInfo").textContent="Experimental · "+s.wiring+" board ("+s.name+") · CPU1 "+s.active[0]+" · CPU2 "+s.active[1]+" · Assumed flash success. Bootloader checks unknown.";
  updateBoardChoice();
  if(s&&+$("case").dataset.family!==s.family)face(s.family);
  for(const el of document.querySelectorAll("[data-key]"))el.disabled=+el.dataset.key?!live:(!s||live);
  for(const el of document.querySelectorAll("[data-mask]")){
    const mask=+el.dataset.mask;
    el.classList.toggle("lit",!!live&&(!mask||!(s.led&mask)));
  }
  for(const id of ["play","step"])$(id).disabled=!live;
  $("loadMode").disabled=!s||sending||loadingSweep;
  $("restart").disabled=$("unload").disabled=!s;
  $("play").textContent=s?.running?"Pause":"Resume";
  const probe=s?.operating?.mode===4?s?.tuning?.points?.at(-1):null;
  $("swrLabel").textContent=probe?"ATU SWR #"+probe[0]:"ATU SWR";
  const values={
    clock:((s?.ms||0)/1000).toFixed(3)+" s",status:!s?"Preview":!live?"Power off":s.running?"Running":"Paused",
    route:s?"INPUT "+s.route[0]+" · ANT "+s.route[2]:"INPUT — · ANT —",
    source:s?.pickup?.active?"RF TAIL":s?.sequencing?"WAITING FOR TX":(s?.driveSeen?"OVERDRIVE SEEN · ":"")+((s?.pickup?s.pickup.watts:s?.enabled)?"RF ON":"RF OFF")+(s?.ptt?" · PTT "+s.ptt:""),
    watts:s?.watts.toFixed(1),temp:s?.temp.toFixed(1),swr:(probe?.[4]??s?.swr)?.toFixed(2),antennaSwr:s?.antennaSwr?.toFixed(2),
    state:s?(s.valid?s.state:"No antenna sample at this frequency"):"No simulation running",
    ind:s?.network.L,cap:s?.network.C,filter:s?"0x"+s.filter.toString(16).toUpperCase():null,
    words:s?.words.toLocaleString(),writes:s?.writes,adc:s?s.adc.join(" · ")+" / "+s.pepADC:null
  };
  for(const [key,value] of Object.entries(values))$(key).textContent=value??"—";
  if(window.displayBench)window.displayBench(s);
  lcd(s);
  if(s?.running){samples.push(s.watts);if(samples.length>149)samples.shift()}
  plot();
}
function options(){
  $("library").replaceChildren(...files.map((f,i)=>new Option(f.name,i)));
  if(pickupAvailable)$("library").add(new Option("AUTO · RF pickup (local)",PICKUP_PAIR));
  if(bundle)$("library").add(new Option("Experimental AUTO \u00b7 "+bundle.replaceAll("_","."),AUTO_PAIR));
  // Preserve the server indexes for loading. Sort only the visible choices.
  const dateKey=name=>name.replace(/^(\d\d)_?(\d\d)_?(\d\d)/,"$3$2$1");
  const groups=new Map();
  packages.forEach((name,i)=>{
    const model=models[+name.slice(-1)];
    if(!groups.has(model))groups.set(model,[]);
    groups.get(model).push({name,i});
  });
  for(const [model,items] of groups){
    const group=document.createElement("optgroup");
    group.label=model+" · "+items.length+" stock";
    items.sort((a,b)=>dateKey(b.name).localeCompare(dateKey(a.name)));
    for(const {name,i} of items)group.append(new Option(model+" · "+name,-2-i));
    $("library").append(group);
  }
  if(current===-1)$("library").prepend(new Option(last?(last.auto?"AUTO replacement":"Custom stock pair"):"Choose stock firmware or AUTO…",-1));
  $("library").value=current;

  $("library").disabled=files.length+packages.length+Number(!!bundle)+Number(pickupAvailable)<(current===-1?1:2);
}
const stateValues=["freq","power","port","ant","peakW","peakMs","alcDelay","r","x"];
const stateChecks=["rf","ptt","alc"];
$("saveState").onclick=()=>queue(async()=>{
  if(!confirm("Save the current board? This replaces any previous local state for this firmware pair and hardware."))return;
  const ui={values:stateValues.map(id=>$(id).value),checks:stateChecks.map(id=>$(id).checked),loads:[...loads]};
  const result=await request({op:"saveState",ui});
  $("stateResult").textContent="Saved locally at "+(result.ms/1000).toFixed(3)+" s";
});
$("loadState").onclick=()=>queue(async()=>{
  if(!confirm("Replace the current session, including virtual EEPROM, with the saved state?"))return;
  const {state,ui}=await request({op:"loadState"});
  reset();
  for(const [ant,a] of ui.loads)loads.set(ant,a);
  render(state);
  stateValues.forEach((id,i)=>$(id).value=ui.values[i]);
  antenna();
  if(!$("r").disabled)for(const id of ["r","x"])$(id).value=ui.values[stateValues.indexOf(id)];
  stateChecks.forEach((id,i)=>$(id).checked=ui.checks[i]);
  $("stateResult").textContent="Restored at "+(state.ms/1000).toFixed(3)+" s · Press Resume to continue";
  notice("Board restored and paused. Press Resume to continue.");
});
function antenna(){
  const a=loads.get($("ant").value);
  $("r").value=a?.r??50;$("x").value=a?.x??0;
  const custom=$("loadMode").querySelector('[value="custom"]');
  custom.hidden=!(a?.name&&(!a.mode||a.mode==="custom"));
  custom.textContent=custom.hidden?"My sweep":a.name;
  $("loadMode").value=a?.sweep?(a.mode||"custom"):"manual";
  $("loadMode").title=$("loadMode").selectedOptions[0].textContent;
  for(const id of ["r","x"]){
    $(id).disabled=!!a?.sweep;
    $(id).placeholder=a?.sweep?"Auto":"";
    if(a?.sweep)$(id).value="";
  }
}
function reset(){
  if(typeof priorBoard!=="undefined")priorBoard="";
  $("changes").textContent="No comparison yet";
  samples=[];loads.clear();
  $("ptt").checked=$("rf").checked=true;
  $("freq").value="7.140";$("power").value=5;$("peakW").value=$("peakMs").value=0;$("alc").checked=false;$("alcDelay").value=3;
  $("ant").value=$("port").value=1;antenna();
}
function select(i){
  queue(async()=>{
    const replacement=i===AUTO_PAIR||i===PICKUP_PAIR;
    const f=replacement?{name:"Experimental AUTO"}:i<=-2?{name:packages[-2-i]}:files[i];
    if(!f||f.size>1048576)throw Error("Select an image up to 1 MiB");
    notice("Checking "+f.name+" …");
    let s;
    try{s=replacement?await request({op:"experimental",pickup:i===PICKUP_PAIR,profile:fixtures[$("model").value]}):i<=-2?await request({op:"local",name:f.name,target:stockTarget(),off:true}):await request(null,f,0,true)}
    catch(error){
      if(i>=0&&i!==current){files.splice(i,1);if(current>i)current--;options()}
      throw error;
    }
    current=i;options();reset();render(s);showSlots(await request({op:"slots"}));
    if(replacement){
      $("usePickup").checked=!!s.pickup;
      $("profile").value=s.name;
    }
    notice(s.active[0]+" · Loaded · Power off. Press ON to start both processors.");
  });
}
function add(list){
  if(!list.length||window.playing)return;
  const i=files.length;files.push(...list);options();select(i);
}
$("file").onchange=e=>{add(e.target.files);e.target.value=""};
$("upload").onclick=()=>$("file").click();
window.ondragover=e=>e.preventDefault();
window.ondrop=e=>{e.preventDefault();add(e.dataTransfer.files)};
$("applyBoard").onclick=()=>{
  if(current!==-1&&confirm("Switch to "+models[+$("model").value]+" with a fresh virtual EEPROM? The current simulated settings will be replaced."))select(current);
};
$("library").onchange=()=>select(+$("library").value);
// The model selector controls the next stock boot. Keep a running board intact.
const fixtures={};
function stockTarget(){
  return $("target").checked?"":fixtures[$("model").value];
}
function updateBoardChoice(){
  const auto=$("target").checked;
  $("model").disabled=auto;
  if(auto&&last)$("model").value=current!==-1&&current!==AUTO_PAIR&&current!==PICKUP_PAIR?+last.active[0].slice(-1):last.family;
  $("applyBoard").hidden=!last||current===-1||+$("model").value===last.family;
}
$("target").onchange=$("model").onchange=()=>{
  updateBoardChoice();
  if(!last)face(+$("model").value);
  notice(!$("applyBoard").hidden?"Apply hardware to switch boards, or select another package. The current board is unchanged.":
    $("target").checked?"Hardware follows the firmware selection.":"Next load uses "+models[+$("model").value]+" hardware.");
};
$("help").onclick=()=>$("guide").showModal();
$("close").onclick=()=>$("guide").close();
$("play").onclick=()=>command("run",{value:!last.running});
for(const id of ["restart","step","unload"])$(id).onclick=()=>command(id);
$("invert").onclick=()=>{
  inverted=!inverted;
  for(const c of matrices.slice(0,3))lcd(c.frame||null,c.id);
};
$("vectorLayout").value=localStorage.getItem("vectorLayout")||"modern";
$("vectorLayout").onchange=()=>{
  localStorage.setItem("vectorLayout",$("vectorLayout").value);
  $("lcdView").value="vector";
  $("lcdView").onchange();
};
$("lcdView").onchange=()=>{

  savedView=$("lcdView").value;
  localStorage.setItem("lcdView",savedView);
  for(const c of matrices){sizeLCD(c);lcd(c.frame||null,c.id)}
};
$("lcd").onclick=$("lcdZoom").onclick=()=>{
  $("lcdViewer").showModal();
  sizeLCD($("lcdLarge"));
  lcd(last,"lcdLarge");
};
// The selected antenna owns its manual values and its last loaded sweep.
for(const id of ["r","x"])$(id).addEventListener("input",()=>{
  const ant=$("ant").value;
  loads.set(ant,{...loads.get(ant),r:$("r").valueAsNumber,x:$("x").valueAsNumber});
});
$("ant").onchange=antenna;
let loadingSweep=false;
$("loadMode").onchange=()=>{
  const ant=$("ant").value, mode=$("loadMode").value;
  const a=loads.get(ant)||{};
  if(mode==="upload"){
    antenna();
    $("sample").click();
  }else if(mode==="manual"||mode==="custom"){
    loads.set(ant,{...a,sweep:mode==="custom"});
    antenna();
  }else assignSweep(mode);
};
$("sample").onchange=e=>{
  const file=e.target.files[0];
  e.target.value="";
  if(file)assignSweep("custom",file);
};
function assignSweep(mode,file){
  const ant=$("ant").value;
  loadingSweep=true;
  $("loadMode").disabled=true;
  $("transmit").disabled=true;
  queue(async()=>{
    try{
      if(file?.size>1000000)throw Error("Sweep exceeds 1 MB");
      const input=file?{data:await file.text()}:{example:mode};
      const state=await request({op:"sweep",ant:+ant,...input});
      loads.set(ant,{...loads.get(ant),name:file?.name||mode,mode,sweep:true});
      render(state);
      notice("ANT "+ant+" uses "+(file?.name||mode)+" on the next transmission.");
    }finally{
      loadingSweep=false;
      $("loadMode").disabled=!last||!!(last.enabled||last.ptt||last.sequencing);
      $("transmit").disabled=!last?.live||txBusy;
      antenna();
    }
  });
}
const pickupInputs={delay:"rfDelay",decay:"rfDecay",residual:"rfFloor",ignore:"rfIgnore",peak:"rfPeak",an4:"failADC",counter:"failCounter",disconnected:"disconnectGuard",shared_loss:"sharedLoss"};
const failure=k=>k==="an4"||k==="counter";
for(const [key,id] of Object.entries(pickupInputs)){
  const el=$(id);
  el.onchange=()=>{
    if(!el.reportValidity())return;
    const value=el.type==="number"?el.valueAsNumber:failure(key)?!el.checked:el.checked;
    command("pickup",{[key]:value});
  };
}
function pickupReadout(s){
  const p=s?.pickup;
  $("pickupPanel").hidden=!p;
  if(!p)return;
  for(const [key,id] of Object.entries(pickupInputs)){
    const el=$(id);
    el.disabled=p.active&&["delay","decay","residual","ignore"].includes(key);
    if(document.activeElement===el)continue;
    if(el.type==="number")el.value=p.settings[key];
    else el.checked=failure(key)?!p.settings[key]:p.settings[key];
  }
  $("blindPickup").hidden=!p.settings.shared_loss&&(p.settings.an4||p.settings.counter);
  $("blindPickup").textContent=p.settings.shared_loss?
    "Shared pickup lost. Counter, AN4, ALC and drive protection lose their source.":
    "AN4 and counter disabled. Only the proposed extra detector can see persistent input RF.";
  const flags=p.notice||p.seen;
  const reasons=[p.seen&16?"Output without input sense":"",flags&8?"No quiet permit":"",flags&4?"RF during travel":"",flags&2?"Counter only":"",flags&1?"RF held":""].filter(Boolean);
  const status=reasons.length?" · "+(p.notice?"":"Earlier ")+reasons.join(" / "):"";
  const detector=p.permit===4?"quiet":p.permit===2?"RF present":"invalid";
  $("pickupLive").textContent=p.watts.toFixed(3)+" W in · AN4 "+p.adc+" · "+(p.counter/1000).toFixed(3)+" MHz pickup · Extra detector "+detector+" · "+(p.mask===3?"Inhibited":"Input "+p.mask+" permitted")+status;
  $("driveProtection").textContent="RA14 "+(p.ra14_low?"LOW · drive trip":"HIGH · no trip")+" / Analog inhibit "+(p.analog_inhibit?"active":"inactive")+" / No trip does not prove silence.";
  const ms=v=>v==null?"—":v+" ms";
  $("pickupTimes").textContent="Inhibit "+ms(p.inhibit)+"   /   Below 1 mW "+ms(p.quiet)+"   /   First relay command "+ms(p.command)+(p.command==null?"":" at "+p.commandW+" W");
}
function generatorInput(){
  const ant=$("ant").value;
  const v=id=>$(id).valueAsNumber;
  const load=loads.get(ant)?.sweep?{sweep:true}:{r:v("r"),x:v("x"),sweep:false};
  return {ant:+ant,port:+$("port").value,khz:Math.round(v("freq")*1000),watts:v("power"),
          alc:$("alc").checked,alcDelay:v("alcDelay"),...load};
}
function releaseSignals(){return command("release")}
$("transmit").onclick=async()=>{
  if(txBusy||loadingSweep||!last?.live)return;
  requestAnimationFrame(frameBench);
  txBusy=true;
  $("transmit").disabled=true;
  try{
    if(last.pickup?.active)return await command("stopRF");
    if(last.enabled||last.ptt||last.sequencing)return await releaseSignals();
    const d={...generatorInput(),op:"signal",sequence:$("waitForTx").checked,
      peakW:$("peakW").valueAsNumber,peakMs:$("peakMs").valueAsNumber,
      enabled:$("rf").checked,ptt:$("ptt").checked};
    if(!d.enabled&&!d.ptt)return notice("Select RF drive or PTT first.",true);
    await queue(async()=>{
      render(await request(d));
      notice("Signal set to "+d.khz+" kHz · ANT "+d.ant);
    });
  }finally{
    txBusy=false;
    $("transmit").disabled=!last?.live;
  }
};
document.onvisibilitychange=()=>{
  speedWindow.length=0;
  if(document.hidden&&last?.live){if(window.playing)$("stop").click();command(last.pickup?"stopRF":"release")}
  if(!document.hidden&&last)command("poll");
};
window.addEventListener("pagehide",event=>{
  if(last&&!event.persisted)fetch("/api",{method:"POST",headers,keepalive:true,
    body:JSON.stringify({op:"unload"})}).catch(()=>{});
});
async function poll(){
  const start=performance.now(),active=!window.playing&&last?.running&&!document.hidden;
  if(active)await command("poll");
  // Include request processing in the polling period. Never queue a backlog.
  setTimeout(poll,active?Math.max(0,(last?.auto?60:85)-(performance.now()-start)):85);
}
options();render(null);
queue(async()=>{
  const info=await request({op:"catalog"});
  models=info.models;
  for(const v of info.versions){
    const label=v==="current"?"Local development build":v.replace(/^v(\d+)_(\d+)_(\d+)$/,"v$1.$2.$3");
    $("version").add(new Option(label+(v===info.experimental?" · bundled":""),v));
  }
  for(const n of info.builds)$("profile").add(new Option(n,n));
  models.forEach((name,i)=>{
    if(!i)return;
    $("model").add(new Option(name,i));
    fixtures[i]=info.builds.find(n=>n.startsWith("08_06_26_A")&&n.endsWith(".pk"+i));
  });
  for(const name of [...info.builds,...(info.stockOnly||[])]){
    const li=document.createElement("li");li.textContent=name+((info.stockOnly||[]).includes(name)?" (stock only)":"");$("supported").append(li);
  }
  for(let i=1;i<=6;i++)$("ant").add(new Option("ANT "+i,i));
  localStates=!!info.localStates;
  pickupAvailable=!!info.pickup;
  bundle=info.experimental||"";
  packages=info.packages||[];
  options();
  $("model").value=2;face(2);render(null);
  notice("Preview a panel or load firmware to detect the model automatically. "+(info.builds.length+(info.stockOnly||[]).length)+" supported builds.");
  if(!info.packages||typeof panelAudio==="undefined"||typeof instruments==="undefined"){
    $("target").disabled=$("sound").disabled=true;
    notice("Older server detected. Open the updated Start-Web session for sound, target selection and instruments.",true);
  }else if(packages.length)notice("Choose one of "+packages.length+" stock packages or Experimental AUTO, then press ON.");
  poll();
});
