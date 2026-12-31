"use strict";
let staged=[], recording=false, recorded=[], previousTime=0, stopping=false, priorBoard=null;
const actions=new Set(["key","signal","pins","release","serial","fault","supply"]);
function showSlots(result){
  staged=result.slots;
  for(const side of [1,2]){
    const s=staged.find(x=>x.side===side);
    $("slot"+side).textContent=s?s.name+(s.auto?" @"+s.version:"")+" · "+s.pages+" pages\nSHA-256 "+s.sha:"Empty";
  }
  const both=staged.length===2;
  const mixed=both&&staged[0].auto!==staged[1].auto;
  const mismatch=both&&!mixed&&!staged[0].auto&&staged[0].name.slice(-1)!==staged[1].name.slice(-1);
  $("pickupChoice").hidden=!pickupAvailable||!both||!staged.every(x=>x.auto&&x.version===staged[0].version&&[bundle,"current"].includes(x.version));
  if($("pickupChoice").hidden)$("usePickup").checked=false;
  $("program").disabled=!both||mismatch;
  $("profile").disabled=mixed||!staged.some(x=>x.auto);
  if(both&&!mixed&&staged[0].auto&&staged[0].version!==staged[1].version){
    $("flash").textContent="Different AUTO versions. For reliable transmit timing, stage both CPUs from the same build.";
    return;
  }
  if(both&&!mixed&&!mismatch&&!staged[0].auto&&staged[0].name!==staged[1].name){
    $("flash").textContent="Experimental pair · CPU1 wiring profile · Compatibility unverified";
    return;
  }
  $("flash").textContent=mixed?"Mixed SPI · Receive-only · Stock application selects the board profile":mismatch?"Select the same amplifier family.":both?"Staged · "+staged.reduce((n,s)=>n+s.pages,0)+" pages":"Choose both CPU images.";
}
function newBoard(state){
  current=-1;reset();render(state);options();
  $("cutReport").hidden=true;
  $("changes").textContent="Take a snapshot to compare EEPROM.";
  $("keep").checked=false;
  $("profile").value=state.name;
}
function stage(fn){
  queue(async()=>{
    try{showSlots(await fn());notice("Staged. The active processors have not changed.")}
    catch(e){$("flash").textContent=e.message;throw e}
  });
}
for(const side of [1,2]){
  $("pick"+side).onclick=()=>$("cpu"+side).click();
  $("cpu"+side).onchange=e=>{
    const f=e.target.files[0];e.target.value="";
    if(f)stage(()=>request(null,f,side));
  };
  $("reset"+side).onclick=()=>command("reset",{side});
}
for(const btn of document.querySelectorAll("[data-guest]")){
  btn.onclick=()=>stage(()=>request({op:"stage",side:+btn.dataset.guest[0],variant:btn.dataset.guest,version:$("version").value}));
}
$("discard").onclick=()=>stage(()=>request({op:"discard"}));
$("program").onclick=()=>queue(async()=>{
  if(last&&!(await confirmSwap()))return;
  if(!$("cut").checkValidity()){$("cut").reportValidity();return}
  const data={op:"program",pickup:$("usePickup").checked,off:true,target:staged.some(x=>x.auto)?"":stockTarget(),profile:$("profile").value,cut:$("cut").valueAsNumber,keep:$("keep").checked};
  $("flash").textContent="Programming scratch flash…";
  try{
    const result=await request(data);
    const f=result.flash;
    if(result.state)newBoard(result.state);
    $("flash").textContent=f.complete?"CPU "+f.programmed.join(" + ")+" · Verified "+f.verified+" pages · Power off. Press ON to start.":
      "Cut at CPU"+f.side+" +"+f.offset+" · "+f.verified+" verified · Running board unchanged";
    notice($("flash").textContent);
  }catch(e){$("flash").textContent=e.message;throw e}
});
async function confirmSwap(){
  return +$("cut").value!==0||$("keep").checked||confirm("Boot with a fresh virtual EEPROM? Export the current board first to keep a copy.");
}
for(const [i,label] of ["USB attached","USB open","DTR","RTS","REMOTE ON","CAT2 ON","PTT1","PTT2"].entries()){
  const line=document.createElement("label"),box=document.createElement("input");
  line.className="inline";box.type="checkbox";box.id="line"+i;
  box.checked=i<2;line.append(box,label);$("cables").append(line);
}
function activate(tab){
  for(const b of document.querySelectorAll("[data-tab]")){
    const on=b.dataset.tab===tab;
    $(b.dataset.tab).hidden=!on;
    b.setAttribute("aria-pressed",on);
  }
}
for(const btn of document.querySelectorAll("[data-tab]"))btn.onclick=()=>activate(btn.dataset.tab);
activate("wiring");
$("pins").onclick=()=>command("pins",{lines:Array.from({length:6},(_,i)=>$("line"+i).checked),
  ptt:+$("line6").checked+2*$("line7").checked});
$("clearPins").onclick=releaseSignals;
$("tcpToggle").onclick=()=>command("tcp",{enabled:!last?.tcp,rear:$("rearEnable").checked,remote:$("remoteEnable").checked});
const sendFormat=$("sendFormat"), asciiText=$("asciiText"), lineEnding=$("lineEnding");
function showSendFormat(){
  const ascii=sendFormat.value==="ascii";
  $("hex").parentElement.hidden=ascii;
  asciiText.parentElement.hidden=lineEnding.parentElement.hidden=!ascii;
  asciiText.setCustomValidity("");
}
if(localStorage.getItem("sendFormat")==="ascii")sendFormat.value="ascii";
showSendFormat();
sendFormat.onchange=()=>{
  showSendFormat();
  localStorage.setItem("sendFormat",sendFormat.value);
};
asciiText.oninput=lineEnding.onchange=()=>asciiText.setCustomValidity("");
$("serialSend").onsubmit=event=>{
  event.preventDefault();
  if($("send").disabled)return;
  let hex=$("hex").value;
  if(sendFormat.value==="ascii"){
    const suffix={none:"",CR:"\r",LF:"\n",CRLF:"\r\n"}[lineEnding.value];
    const text=asciiText.value+suffix;
    if(/[^\x20-\x7e]/.test(asciiText.value)){
      asciiText.setCustomValidity("Use printable ASCII characters. Choose Hex for binary data.");
    }else if(!text.length||text.length>128){
      asciiText.setCustomValidity("Send 1 to 128 bytes including the line ending.");
    }
    if(!asciiText.reportValidity())return;
    hex=Array.from(text,c=>c.charCodeAt(0).toString(16).padStart(2,"0")).join(" ");
  }
  const uart=$("uart").value;
  const port=uart==="USB"&&last?.tcp?.REMOTE!==undefined?"REMOTE":uart;
  command("serial",{port,hex});
};
for(const id of ["inject","clear"])$(id).onclick=()=>command("fault",{name:$("fault").value,on:id==="inject"});
$("supply").onclick=()=>command("supply",{on:last.bench.supply!=="PA model"});
const serialView=$("serialView");
const savedSerialView=localStorage.getItem("serialView");
if(["hex","ascii","both"].includes(savedSerialView))serialView.value=savedSerialView;
function serialAscii(hex){
  return hex.split(" ").map(pair=>{
    const byte=parseInt(pair,16);
    if(byte===13)return "\\r";
    if(byte===10)return "\\n";
    if(byte===9)return "\\t";
    if(byte===92)return "\\\\";
    return byte>=32&&byte<=126?String.fromCharCode(byte):"\\x"+pair.toUpperCase();
  }).join("");
}
function drawSerial(s){
  const view=serialView.value;
  $("serialHint").textContent="Last 48 bytes per UART"+(view==="hex"?"":" · Controls shown as \\r, \\n, \\t or \\xNN");
  if(!s?.bench)return;
  const labels=[s.tcp?.REMOTE!==undefined?"REMOTE":"USB","CAT1","CAT2","ANT"];
  const text=labels.map((label,i)=>{
    const hex=s.bench.serial[i];
    const prefix=(label+" TX").padEnd(11);
    if(!hex)return prefix+"—";
    if(view==="hex")return prefix+hex;
    const ascii=serialAscii(hex);
    return prefix+(view==="both"?hex+"\n"+" ".repeat(prefix.length)+ascii:ascii);
  }).join("\n");
  if($("serial").textContent!==text)$("serial").textContent=text;
}
serialView.onchange=()=>{
  localStorage.setItem("serialView",serialView.value);
  drawSerial(last);
};
function displayBench(s){
  drawSerial(s);
  $("tcpRow").hidden=!localStates||!!s?.bench?.mixed;
  $("tcpToggle").disabled=!s?.live;
  $("tcpToggle").textContent=s?.tcp?"Disable TCP":"Enable TCP";
  drawRear(s);
  $("supply").disabled=!s||s.auto;
  $("supply").textContent=s?.bench.supply==="PA model"?"Use fixed source":"Use PA model";
  for(const id of ["reset1","reset2","pins","clearPins","send","inject","clear","restore","backup","diff","dump","import","record","replay"])$(id).disabled=!s;
  $("pairName").textContent=s?"CPU1 "+s.active[0]+" · CPU2 "+s.active[1]+(!s.auto&&s.active[0]!==s.active[1]?" · Experimental":""):"Choose CPU1 and CPU2 independently";
  if(window.drawCircuit)window.drawCircuit(s);
  $("thermalPanel").hidden=!s?.thermal||!!s?.bench?.mixed;
  $("rampLabel").hidden=!s?.thermal?.auto;
  $("applyThermal").disabled=!s||!!(s.ptt||s.enabled||s.sequencing);
  if(!s){$("rf").disabled=false;priorBoard=null;$("changes").textContent="No comparison yet";$("hardware").replaceChildren();$("serial").textContent="No board loaded";$("wake").textContent="";return}
  const b=s.bench;
  if(b.mixed){
    for(const k of [9,13])document.querySelector('[data-key="'+k+'"]').disabled=true;
    $("inject").disabled=$("clear").disabled=true;
    $("pairName").textContent+=" · RX monitor";
  }
  $("rf").disabled=!!b.mixed;
  if(b.mixed)$("rf").checked=false;
  const id=s.audio?.board??s.name;
  if($("wake").dataset.ptt!==String(s.ptt)){
    $("wake").dataset.ptt=String(s.ptt);
    $("line6").checked=!!(s.ptt&1);$("line7").checked=!!(s.ptt&2);
  }
  if(priorBoard!==id){
    if(s.thermal){
      $("rampDrive").checked=s.thermal.ramp;
      $("paCurve").value=s.thermal.variable?"variable":"fixed";
      $("thermalModel").value=s.thermal.junction==null?"one":"two";
      $("ambient").value=s.thermal.ambient;
      $("airflow").value=s.thermal.airflow;
    }
    $("profile").value=s.name;
    for(let i=0;i<6;i++){
      $("line"+i).disabled=i>=2&&s.auto;
      $("line"+i).checked=b.lines[i];
    }
    priorBoard=id;
  }
  $("pinInfo").textContent=s.auto?"AUTO supports virtual UARTs and PTT. External wake is unavailable.":"Wake inputs persist through ON and Restart. USB wakes with RTS on and DTR off.";
  $("wake").textContent="PTT "+["OFF","1","2","BOTH"][s.ptt]+(b.remote?" · REMOTE ACTIVE":"");

  const values={"PA rail · V":b.volts,"Current · A":b.amps,"RF1 command":b.bias?"Inhibit":"Released",
    "ALC fixture":b.alc,"P0 / P1":b.pots.map(v=>v??"—").join(" / "),"Fans · rpm":b.fan.join(" / ")||"—",
    "Expanders 20 / 21 / 22":b.words.join(" / "),"CPU2 ADC 0–5":b.peer.join(" "),
    "Injected faults":b.faults.join(", ")||"None","AUTO CPU1 / CPU2 fault bits":b.error.join(" / ")||"—"};
  if(s.thermal?.ramp)values["Test source · W"]=s.inputW.toFixed(1);
  if(s.thermal?.junction!=null)values["Est. junction · °C"]=s.thermal.junction;
  $("hardware").replaceChildren(...Object.entries(values).map(([k,v])=>{
    const row=document.createElement("div"),val=document.createElement("b");
    val.textContent=v??"—";row.append(k,val);return row;
  }));
}
function download(name,obj){
  const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([JSON.stringify(obj)],{type:"application/json"}));
  a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
$("applyThermal").onclick=()=>command("thermal",{ramp:$("rampDrive").checked,variable:$("paCurve").value==="variable",two:$("thermalModel").value==="two",
  ambient:$("ambient").valueAsNumber,airflow:$("airflow").valueAsNumber});
function storage(op,file){
  queue(async()=>{
    try{
      if(file?.size>600000)throw Error("Snapshot too large");
      const obj=file?JSON.parse(await file.text()):{};
      const res=await request({...obj,op});
      if(op==="restore"){
        reset();render(res);$("changes").textContent="Baseline restored. Board rebooted.";return;
      }
      if(op==="dump"){
        download(last.name+".eeprom.json",res);render(await request({op:"poll"}));return;
      }
      render(res.state);
      const hex=(n,len=2)=>n.toString(16).padStart(len,"0").toUpperCase();
      $("changes").textContent=res.size+" bytes · "+res.count+" changed · Baseline → Current"+
        (res.count>128?" · First 128 shown":"")+"\n"+res.first.map(([i,a,b])=>"0x"+hex(i,5)+"    "+hex(a)+" → "+hex(b)).join("\n");
    }catch(e){$("changes").textContent=e.message;throw e}
  });
}
for(const op of ["backup","diff","dump","restore"])$(op).onclick=()=>{
  if(op!=="restore"||confirm("Replace virtual EEPROM with the baseline and reboot?"))storage(op);
};
$("import").onclick=()=>$("eeFile").click();
$("eeFile").onchange=e=>{const f=e.target.files[0];e.target.value="";if(f)storage("import",f)};
function recordWait(ms){
  if(ms>0)recorded.push({op:"wait",ms});
}
function captureAction(d,s){
  if(!recording||!d||!actions.has(d.op))return;
  recordWait(Math.max(0,last.ms-previousTime));recorded.push(d);previousTime=last.ms;
  $("sequence").value=JSON.stringify(recorded,null,2);
}
$("record").onclick=()=>{
  recorded=[];recording=true;previousTime=last.ms;$("progress").textContent="RECORDING";$("sequence").value="[]";
};
$("stop").onclick=()=>{
  if(recording){
    recordWait((last?.ms||0)-previousTime);
    $("sequence").value=JSON.stringify(recorded,null,2);recording=false;
  }
  stopping=true;$("progress").textContent="STOPPED";
};
$("saveScript").onclick=()=>queue(async()=>download("scenario.json",JSON.parse($("sequence").value)));
$("loadScript").onclick=()=>$("scriptFile").click();
$("scriptFile").onchange=e=>{
  const f=e.target.files[0];e.target.value="";
  if(f)queue(async()=>{
    if(f.size>65536)throw Error("Sequence exceeds 64 KiB");
    $("sequence").value=JSON.stringify(JSON.parse(await f.text()),null,2);
  });
};
async function waitVirtual(ms){
  while(ms>0&&!stopping){
    const dt=Math.min(ms,last.auto?40:250);
    render(await request({op:"advance",ms:dt}));ms-=dt;
    if(!last.live)throw Error("Board powered down");
  }
}
function runSequence(batch){
  if(window.playing)return;
  queue(async()=>{
    const script=JSON.parse($("sequence").value);
    if(!Array.isArray(script)||!script.length||script.length>500)throw Error("Expected 1–500 actions");
    let duration=0;
    for(const a of script){
      if(a.op==="wait"&&Number.isInteger(a.ms)&&a.ms>=0)duration+=a.ms;
      else if(!actions.has(a.op))throw Error("Unknown or invalid action");
      if(batch&&a.sweep)throw Error("Batch requires constant loads. Sweeps are session-specific.");
    }
    if(duration>120000)throw Error("Sequence exceeds 120 simulated seconds");
    if(batch&&(!files.length||!confirm("Start each listed package with a fresh EEPROM? This replaces the current board.")))return;
    stopping=false;recording=false;window.playing=true;
    $("results").textContent="";
    for(const el of document.querySelectorAll(".toolbar,#case,.transport,.bench,#manager,#wiring,#monitor,#storage"))el.inert=true;
    try{
      for(const [i,file] of (batch?files:[null]).entries()){
        if(stopping)break;
        if(file){
          const state=await request(null,file);current=i;reset();options();render(state);
          showSlots(await request({op:"slots"}));
        }
        render(await request({op:"run",value:false}));
        $("progress").textContent=last.name+" · START";
        if(file)await waitVirtual(10500);
        for(const [j,a] of script.entries()){
          if(stopping)break;
          $("progress").textContent=last.name+" · "+(j+1)+"/"+script.length;
          if(a.op==="wait")await waitVirtual(a.ms);
          else render(await request(a));
        }
        $("results").textContent+=last.name+" · "+last.ms+" ms · "+last.watts+" W · "+last.writes+" writes · "+last.state+"\n"+last.lines.join("\n")+"\n";
      }
      $("progress").textContent=stopping?"STOPPED":"COMPLETE";
    }catch(e){$("progress").textContent="ERROR";$("results").textContent+=e.message;throw e}
    finally{
      window.playing=false;
      for(const el of document.querySelectorAll("[inert]"))el.inert=false;
      if(last)render(await request({op:"release"}));
    }
  });
}
$("batch").onclick=()=>runSequence(true);
$("replay").onclick=()=>runSequence(false);
showSlots({slots:[]});displayBench(null);
function drawRear(s){
  const rearPorts={USB:17332,CAT1:17334,CAT2:17335,REMOTE:17336,ANT:17337,IO:17338,AUX:17339};
  const tcp=s?.tcp, r=s?.rear;
  $("rearPanel").hidden=!r;
  for(const id of ["rearEnable","remoteEnable"])$(id).disabled=!!tcp;
  const names=tcp?Object.keys(tcp):[$("remoteEnable").checked?"REMOTE":"USB","CAT1","CAT2",...($("rearEnable").checked?["ANT","IO","AUX"]:[])];
  $("tcpStatus").textContent="127.0.0.1 · "+names.map(n=>n+" "+rearPorts[n]+(tcp?(tcp[n]?" connected":" listening"):"")).join(" · ");
  $("uart").options[0].value="USB";
  $("uart").options[0].textContent=tcp?.REMOTE!==undefined?"PORT remote":"USB";
  if(!r)return;
  const a=r.aux;
  const pins={USB:"CPU1 U2",REMOTE:"CPU1 U2",ANT:"CPU1 U1",IO:"PTT / RF",AUX:"Band data",CAT1:"CPU2 U2",CAT2:"CPU2 U1"};
  if(!$("sockets").children.length){
    for(const [key,title] of Object.entries(pins)){
      const box=document.createElement("div");
      box.id="jack"+key;
      box.className="jack";
      box.append(key==="REMOTE"?"PORT · CTRL":key==="ANT"?"PORT · ANT":key,document.createElement("i"));
      const label=document.createElement("small");
      label.textContent=title;
      box.append(label);
      $("sockets").append(box);
    }
  }
  for(const key in pins){
    const box=$("jack"+key);
    box.classList.toggle("linked",!!tcp?.[key]);
    box.classList.toggle("listen",tcp?.[key]===false);
    box.title=tcp && key in tcp?"127.0.0.1:"+rearPorts[key]+(tcp[key]?" connected":" listening"):"No listener";
  }
  $("rearState").textContent=[
    "PTT "+(["off","1","2","both"][r.ptt]),"TX permit "+(r.permit||"none"),
    "REMOTE "+r.remote_on.map(v=>v?"on":"off").join("/"),
    "ALC "+(r.alc_v==null?"—":r.alc_v.toFixed(2)+" V"),
    "RF "+(r.drive_w==null?"—":r.drive_w.toFixed(2)+" W"),
    a?"AUX "+a.code1.toString(16).toUpperCase()+"/"+a.code2.toString(16).toUpperCase()+" · RLY "+a.relay1+"/"+a.relay2+" · PORT route "+a.route:"AUX unavailable"
  ].join("   ·   ");
}
