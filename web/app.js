"use strict";
const $=id=>document.getElementById(id);
const token=location.hash.slice(1)||sessionStorage.labToken||"";
sessionStorage.labToken=token;
history.replaceState(null,"","/");
const headers={Authorization:"Bearer "+token,"X-Lab":crypto.randomUUID()};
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
    if(op==="restart") reset();
    if(op==="unload"){$("cutReport").hidden=true;files=[];current=-1;reset();options();showSlots({slots:[]})}
    render(state.name?state:null);
  });
}
const labels=["ON","INPUT","◀ BAND","BAND ▶","ANT","L −","L +","C −","C +","TUNE","OFF","PWR","DISP","OP","CAT","◀","▶","SET"];
function face(id){
  $("case").dataset.family=id;
  $("name").textContent="Expert "+models[id];
  const wide=id===1;
  function wing(side,keys,lights){
    const grid=document.createElement("div"),leds=document.createElement("div");
    grid.className="keys";leds.className="leds";
    for(const k of keys){
      const btn=document.createElement("button");
      btn.textContent=(wide&&({11:"POWER",12:"DISPLAY",13:"OPERATE"})[k])||labels[k];
      btn.dataset.key=k;
      btn.onclick=()=>k?command("key",{key:k,hold:$("hold").checked?3500:null}):command("restart");
      grid.append(btn);
    }
    for(const [mask,name] of lights){
      const lamp=document.createElement("span");
      lamp.dataset.mask=mask;lamp.textContent=name;leds.append(lamp);
    }
    $(side).replaceChildren(grid,leds);
  }
  wing("left",wide?[1,4,5,6,2,3,7,8,9]:[1,5,6,4,7,8,2,3,9],[[128,"AL"],[64,"TUNE"],[32,"SET"]]);
  wing("right",wide?[12,15,16,0,13,17,14,10,11]:[15,16,0,14,12,10,17,11,13],[[0,"ON"],[16,"OP"],[8,"TX"]]);
}
// Align the 240 x 64 dot matrix to whole physical pixels, even at fractional
// OS scaling. Leave the native framebuffer alone for LCD comparisons.
const savedView=localStorage.getItem("lcdView");
$("lcdView").value=["exact","smooth","vector"].includes(savedView)?savedView:"smooth";
const supersample=document.createElement("canvas");
supersample.width=240*8;
supersample.height=64*8;
function sizeLCD(canvas){
  const box=canvas.parentElement;
  const css=getComputedStyle(box);
  const available=box.getBoundingClientRect().width-parseFloat(css.paddingLeft)-parseFloat(css.paddingRight);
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
  const w=span(240),h=span(64);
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
function lcd(s,id="lcd"){
  if(id==="lcd" && $("lcdViewer").open)lcd(s,"lcdLarge");
  const canvas=$(id);
  canvas.frame=s;
  const vector=$("lcdView").value==="vector";
  vectorPanel(canvas,s,vector,inverted,$("vectorLayout").value);
  if(id==="lcd")$("viewNote").textContent=vector&&!s?.operating?
    (s?.auto&&s.bench?.mixed?.replacement!==2?"Waiting for CPU1":"Vector needs AUTO CPU1 · LCD shown"):"";
  if(canvas.hidden)return;
  const ctx=$(id).getContext("2d");
  const dot=$(id).dot||1;
  const x=(canvas.width-240*dot)/2,y=(canvas.height-64*dot)/2;
  ctx.setTransform(dot,0,0,dot,Math.floor(x),Math.floor(y));
  const colors=inverted?["#082737","#93e6ef"]:["#93e6ef","#082737"];
  ctx.fillStyle=s&&!s.live?"#516065":colors[0];ctx.fillRect(-8,-8,256,80);
  ctx.fillStyle=colors[1];
  if(!s){
    ctx.font="bold 14px monospace";ctx.textAlign="center";
    ctx.fillText($("name").textContent,120,26);ctx.font="10px monospace";
    ctx.fillText("Load firmware to start",120,45);
  }else if(s.live){
    const bits=atob(s.lcd);
    if(canvas.smooth){
      // Draw a continuous foreground run once. The supersampled source
      // avoids seams where two adjacent lit dots meet at fractional scale.
      if(supersample.bits!==s.lcd||supersample.negative!==inverted){
        const hi=supersample.getContext("2d");
        hi.fillStyle=colors[0];hi.fillRect(0,0,1920,512);
        hi.fillStyle=colors[1];
        for(let row=0;row<64;row++){
          let col=0;
          while(col<240){
            if(!bits.charCodeAt(row*240+col)){col++;continue}
            const left=col++;
            while(col<240&&bits.charCodeAt(row*240+col))col++;
            hi.fillRect(left*8,row*8,(col-left)*8,8);
          }
        }
        supersample.bits=s.lcd;supersample.negative=inverted;
      }
      ctx.setTransform(1,0,0,1,0,0);
      ctx.imageSmoothingEnabled=true;
      ctx.imageSmoothingQuality="high";
      ctx.drawImage(supersample,x,y,240*dot,64*dot);
    }else{
      for(let i=0;i<bits.length;i++)if(bits.charCodeAt(i))ctx.fillRect(i%240,i/240|0,1,1);
    }
  }
  $(id).setAttribute("aria-label",s?s.lines.join(" "):"Load firmware to start");
}
function plot(){
  const ctx=$("plot").getContext("2d");
  ctx.clearRect(0,0,820,152);ctx.font="15px monospace";
  for(let w=0;w<=400;w+=100){
    const y=136-w*.30;
    ctx.fillStyle="#8ba4b3";ctx.fillText(w+" W",10,y+5);
    ctx.fillStyle="#293b46";ctx.fillRect(68,y,740,1);
  }
  ctx.beginPath();ctx.strokeStyle="#68edc7";ctx.lineWidth=3;
  samples.forEach((w,i)=>ctx.lineTo(808-(samples.length-i-1)*5,136-w*.30));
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
function render(s){
  if(typeof panelAudio!=="undefined")panelAudio.update(s?.audio);
  if(typeof instruments!=="undefined")instruments(s);
  updateSpeed(s);
  const sending=!!(s?.enabled||s?.ptt);
  const tx=$("transmit");
  tx.disabled=!s?.live||txBusy;
  tx.classList.toggle("danger",sending);
  tx.classList.toggle("primary",!sending);
  tx.setAttribute("aria-pressed",String(sending));
  tx.textContent=sending?"Release":"Transmit";
  last=s;
  const live=s?.live;
  const crossed=s?.wiring&&s.active.some(n=>n!==s.name);
  $("targetInfo").hidden=!crossed;
  if(crossed)$("targetInfo").textContent="Experimental · "+s.wiring+" board ("+s.name+") · CPU1 "+s.active[0]+" · CPU2 "+s.active[1]+" · Assumed flash success. Bootloader checks unknown.";
  const manual=$("target").value==="manual";
  $("model").disabled=!manual;
  if(s&&!manual)$("model").value=s.family;
  if(s&&+$("case").dataset.family!==s.family)face(s.family);
  for(const el of document.querySelectorAll("[data-key]"))el.disabled=+el.dataset.key?!live:!s;
  for(const el of document.querySelectorAll("[data-mask]")){
    const mask=+el.dataset.mask;
    el.classList.toggle("lit",!!live&&(!mask||!(s.led&mask)));
  }
  for(const id of ["play","step","s1p"])$(id).disabled=!live;
  $("restart").disabled=$("unload").disabled=!s;
  $("play").textContent=s?.running?"Pause":"Resume";
  const values={
    clock:((s?.ms||0)/1000).toFixed(3)+" s",status:!s?"Preview":!live?"Power off":s.running?"Running":"Paused",
    route:s?"INPUT "+s.route[0]+" · ANT "+s.route[2]:"INPUT — · ANT —",
    source:(s?.enabled?"RF ON":"RF OFF")+(s?.ptt?" · PTT "+s.ptt:""),
    watts:s?.watts.toFixed(1),temp:s?.temp.toFixed(1),swr:s?.swr?.toFixed(2),
    state:s?(s.valid?s.state:"No antenna sample at this frequency"):"No simulation running",
    ind:s?.network.L,cap:s?.network.C,filter:s?"0x"+s.filter.toString(16).toUpperCase():null,
    words:s?.words.toLocaleString(),writes:s?.writes,adc:s?.adc.join(" · ")
  };
  for(const [key,value] of Object.entries(values))$(key).textContent=value??"—";
  if(window.displayBench)window.displayBench(s);
  lcd(s);
  if(s?.running){samples.push(s.watts);if(samples.length>149)samples.shift()}
  plot();
}
function options(){
  $("library").replaceChildren(...files.map((f,i)=>new Option(f.name,i)));
  packages.forEach((name,i)=>$("library").add(new Option(models[+name.slice(-1)]+" · "+name,-2-i)));
  if(current===-1)$("library").add(new Option(last?(last.auto?"AUTO replacement":"Custom stock pair"):"Choose a .pk1 – .pk5 package",-1),0);
  $("library").value=current;
  $("reloadPackage").disabled=current===-1;
  $("library").disabled=files.length+packages.length<(current===-1?1:2);
}
function antenna(){
  const a=loads.get($("ant").value);
  $("r").value=a?.r??50;$("x").value=a?.x??0;
  $("useSweep").checked=!!a?.sweep;
  $("sweepName").textContent=a?.name||"Use sweep";
}
function reset(){
  if(typeof priorBoard!=="undefined")priorBoard="";
  $("changes").textContent="No comparison yet";
  samples=[];loads.clear();
  $("ptt").checked=$("rf").checked=true;
  $("freq").value="7.140";$("power").value=5;$("gain").value=12;
  $("ant").value=$("port").value=1;antenna();
}
function select(i){
  queue(async()=>{
    const f=i<=-2?{name:packages[-2-i]}:files[i];
    if(!f||f.size>1048576)throw Error("Select an image up to 1 MiB");
    notice("Checking "+f.name+" …");
    let s;
    try{s=i<=-2?await request({op:"local",name:f.name,target:stockTarget(),off:true}):await request(null,f,0,true)}
    catch(error){
      if(i>=0&&i!==current){files.splice(i,1);if(current>i)current--;options()}
      throw error;
    }
    current=i;options();reset();render(s);showSlots(await request({op:"slots"}));
    notice(s.active[0]+" · Loaded · Power off. Press ON to start both processors.");
  });
}
function add(list){
  if(!list.length||window.playing)return;
  const i=files.length;files.push(...list);options();select(i);
}
$("file").onchange=e=>{add(e.target.files);e.target.value=""};
$("upload").onclick=()=>{
  if(!packages.length){$("file").click();return}
  $("pickerHint").textContent=stockTarget()?"Next load uses "+models[+$("model").value]+" hardware.":"Hardware will match the selected firmware.";
  $("packageList").replaceChildren(...packages.map((n,i)=>new Option(models[+n.slice(-1)]+" · "+n,-2-i)));
  $("packageList").selectedIndex=current<=-2?-current-2:0;
  $("firmwarePicker").showModal();
  $("packageList").focus();
};
$("browseFirmware").onclick=()=>{$("firmwarePicker").close();$("file").click()};
$("loadPackage").onclick=()=>{
  if($("packageList").selectedIndex<0)return;
  $("firmwarePicker").close();
  select(+$("packageList").value);
};
$("packageList").ondblclick=()=>$("loadPackage").click();
$("packageList").onkeydown=e=>{if(e.key==="Enter"){e.preventDefault();$("loadPackage").click()}};
window.ondragover=e=>e.preventDefault();
window.ondrop=e=>{e.preventDefault();add(e.dataTransfer.files)};
$("reloadPackage").onclick=()=>{
  if(current!==-1&&confirm("Reload the selected firmware on the chosen target with a fresh virtual EEPROM?"))select(current);
};
$("library").onchange=()=>select(+$("library").value);
// The model selector controls the next stock boot. Keep a running board intact.
const fixtures={};
function stockTarget(){
  return $("target").value==="manual"?fixtures[$("model").value]:"";
}
$("target").onchange=$("model").onchange=()=>{
  const manual=$("target").value==="manual";
  $("model").disabled=!manual;
  if(!manual&&last)$("model").value=last.family;
  if(!last)face(+$("model").value);
  notice((manual?"Next load uses "+models[+$("model").value]+" hardware.":"Next load matches the firmware automatically.")+
    (last?" The current board stays active until you reload or select another package.":""));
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

  localStorage.setItem("lcdView",$("lcdView").value);
  for(const c of matrices){sizeLCD(c);lcd(c.frame||null,c.id)}
};
$("lcd").onclick=$("lcdZoom").onclick=()=>{
  $("lcdViewer").showModal();
  sizeLCD($("lcdLarge"));
  lcd(last,"lcdLarge");
};
$("ant").onchange=antenna;
$("s1p").onclick=()=>$("sample").click();
$("sample").onchange=e=>{
  const f=e.target.files[0],ant=$("ant").value;e.target.value="";
  if(!f)return;
  queue(async()=>{
    if(f.size>1000000)throw Error("Sweep exceeds 1 MB");
    render(await request({op:"sweep",ant:+ant,data:await f.text()}));
    loads.set(ant,{...loads.get(ant),name:f.name,sweep:true});
    if($("ant").value===ant)antenna();
    notice("Sweep loaded for ANT "+ant+". Choose Transmit to activate.");
  });
};
function releaseSignals(){return command("release")}
$("transmit").onclick=async()=>{
  if(txBusy||!last?.live)return;
  txBusy=true;
  $("transmit").disabled=true;
  try{
    if(last.enabled||last.ptt)return await releaseSignals();
    const ant=$("ant").value;
    const v=id=>$(id).valueAsNumber;
    const a={r:v("r"),x:v("x"),sweep:$("useSweep").checked};
    const d={op:"signal",khz:Math.round(v("freq")*1000),watts:v("power"),gain:v("gain"),
      port:+$("port").value,enabled:$("rf").checked,ptt:$("ptt").checked,ant:+ant,...a};
    if(!d.enabled&&!d.ptt)return notice("Select RF drive or PTT first.",true);
    await queue(async()=>{
      render(await request(d));loads.set(ant,{...loads.get(ant),...a});
      notice("Signal set to "+d.khz+" kHz · ANT "+ant);
    });
  }finally{
    txBusy=false;
    $("transmit").disabled=!last?.live;
  }
};
document.onvisibilitychange=()=>{
  speedWindow.length=0;
  if(document.hidden&&last?.live){if(window.playing)$("stop").click();releaseSignals()}
  if(!document.hidden&&last)command("poll");
};
window.addEventListener("pagehide",event=>{
  if(last&&!event.persisted)fetch("/api",{method:"POST",headers,keepalive:true,
    body:JSON.stringify({op:"unload"})}).catch(()=>{});
});
async function poll(){
  if(!window.playing&&last?.running&&!document.hidden)await command("poll");
  setTimeout(poll,85);
}
options();render(null);
queue(async()=>{
  const info=await request({op:"catalog"});
  models=info.models;
  for(const v of info.versions)$("version").add(new Option(v,v));
  for(const n of info.builds)$("profile").add(new Option(n,n));
  models.forEach((name,i)=>{
    if(!i)return;
    $("model").add(new Option(name,i));
    fixtures[i]=info.builds.find(n=>n.startsWith("08_06_26_A")&&n.endsWith(".pk"+i));
  });
  for(const name of info.builds){
    const li=document.createElement("li");li.textContent=name;$("supported").append(li);
  }
  for(let i=1;i<=6;i++)$("ant").add(new Option("ANT "+i,i));
  packages=info.packages||[];
  options();
  $("model").value=2;face(2);render(null);
  notice("Preview a panel or load firmware to detect the model automatically. "+info.builds.length+" supported builds.");
  if(!info.packages||typeof panelAudio==="undefined"||typeof instruments==="undefined"){
    $("target").disabled=$("sound").disabled=true;
    notice("Older server detected. Open the updated Start-Web session for sound, target selection and instruments.",true);
  }else if(packages.length)notice(packages.length+" verified local packages. Select firmware to start. Choose Manual to select the amplifier yourself.");
  poll();
});
