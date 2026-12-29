"use strict";
function drawCircuit(s){
  const set=(id,v)=>$(id).textContent=v;
  const b=s?.bench,net=s?.network;
  set("routeState",!s?"NO BOARD":b.mixed?"RX MONITOR":s.state);
  set("dgIn",s?"IN "+s.route[0]:"—");
  set("dgV",s?b.volts+" V":"—");
  set("dgBias",s?(b.bias?"Inhibit":"Released"):"—");
  set("dgFilter",s?"0x"+s.filter.toString(16):"—");
  set("dgTune",s?"L "+net.L+" C "+net.C:"—");
  set("dgOut",s?"ANT "+s.route[2]:"—");
  const [kin,kout]=b?.pins||[];
  $("powerPath").classList.toggle("on",!!(kin&&kout));
  $("bypassPath").classList.toggle("on",!!s&&!kin&&!kout);
  $("supplyPath").classList.toggle("on",!!b?.volts);
  const mix=b?.mixed;
  $("spiLink").disabled=!mix;
  $("spiFan").disabled=mix?.replacement!==2;
  set("spiLink",mix&&!mix.connected?"Reconnect SPI":"Disconnect SPI");
  set("spiFan",mix&&!mix.tach?"Restore tach pulses":"Stop tach pulses");
  $("railTest").disabled=!mix;
  const rail=mix?.rail;
  set("railReadout",rail?[
    "Target "+rail.target+" V · rail "+rail.volts+" V · SPI feedback "+(rail.feedback?.toFixed(2)??"—")+" V",
    "Stable "+rail.stable+" ms · premature PTT "+(rail.early?"yes":"no"),
    "Blocked · "+rail.blocked.join(", ")
  ].join("\n"):"");
  const a=mix?.audit;
  const mode=mix?.latest["1/35"];
  const health=mix?.latest["2/7"];
  const types={1:"Temperature",2:"PA feedback",3:"Aux rails",4:"Aux / duty",5:"CAT1 / active",6:"CAT2",7:"Health",16:"PTT",33:"CAT1 config",34:"CAT2 config",35:"Mode",48:"Release request",50:"Levels",53:"Service"};
  set("messages",mix?["AUTO CPU"+mix.replacement+" · "+mix.frames+" frames · "+mix.overruns+" overruns",
    "Last received type 0x"+(mix.received>>>26).toString(16)+" · AUTO fault bits "+mix.fault,
    ...(mode===undefined?[]:[
      "IN "+(1+(mode&1))+" · route "+(mode>>1&7)+" · level "+(mode>>4&3)+" · "+(mode&64?"OPERATE":"STANDBY"),
      "Band codes "+(mode>>8&15)+" / "+(mode>>12&15)+" · temperature "+(mode>>16&255)+" · alternate "+(mode>>7&1)+" · flag24 "+(mode>>24&1)+" · selector "+(mode>>25&1)]),
    ...(health===undefined?[]:["IC4…1 "+(health&15).toString(2).padStart(4,"0")+" · inverted RG15 "+(health>>4&1)]),
    "RF0 "+mix.rf0+" · radio inhibit mask "+mix.mask+" · "+(mix.connected?"connected":"disconnected"),
    ...(mix.replacement===2&&a?.length?["Fan demand "+a[15]+"% · reason "+a[14]+" · release requests denied "+a[13]+" · service ignored "+a[11]]:[]),
    ...Object.keys(mix.types).sort().map(k=>{
      const [cpu,t]=k.split("/").map(Number);
      return "CPU"+cpu+"  0x"+t.toString(16).padStart(2,"0")+" "+(types[t]||"Unknown")+" ×"+mix.types[k]+"    latest 0x"+mix.latest[k].toString(16);
    })].join("\n"):
    "Stage one stock application and one approved replacement.");
  if(s&&$("diagram").hidden)return;
  $("coils").replaceChildren();
  if(!s)return;
  for(const [label,v,n] of [["Inductors",net.L,7],["Capacitors",net.C,10],["ANT mask",net.ant_mask,6],["Transfer",kin+2*kout,2]]){
    const row=document.createElement("div"),title=document.createElement("b");
    row.className="bar";title.textContent=label;row.append(title);
    for(let i=0;i<n;i++){
      const bit=document.createElement("span");
      bit.classList.toggle("active",!!(v&(1<<i)));
      bit.textContent=label==="Transfer"?["KIN","K_OUT"][i]:label==="ANT mask"?i+1:i;
      row.append(bit);
    }
    $("coils").append(row);
  }
}
document.querySelector('[data-tab="diagram"]').addEventListener("click",()=>drawCircuit(last));
for(const op of ["cycle","recover"])$(op).onclick=()=>queue(async()=>{
  const el=$("cutReport");el.hidden=false;
  try{
    if(op==="recover"&&last&&!confirm("Repair the retained update and replace the running board?"))return;
    const reply=await request({op});
    if(op==="cycle"){
      el.textContent="Discardable reset probe "+reply.cycles+" · 4096 instruction limit per application\n"+
        reply.chips.map((c,i)=>"CPU"+(i+1)+"   "+c.result+"   PC "+c.pc+"   differing pages "+(c.mismatch.join(",")||"none")).join("\n");
    }else{
      showSlots(reply);newBoard(reply.state);$("cut").value=0;
      $("flash").textContent="Repaired · "+reply.flash.verified+" pages verified";notice($("flash").textContent);
    }
  }catch(e){el.textContent=e.message;throw e}
});
const secondHeaders={...headers,"X-Lab":crypto.randomUUID()};
let reference=null,abortBoth=false;
async function second(data,file){
  const res=await fetch(file?"/upload":"/api",{method:"POST",headers:file?
    {...secondHeaders,"X-Image":file.name.replace(/[^ -~]/g,"_")}:secondHeaders,body:file||JSON.stringify(data)});
  const state=await res.json();
  if(!res.ok)throw Error(state.error||"Reference unavailable");
  return state;
}
function showPair(log=""){
  for(const [s,id] of [[last,"A"],[reference,"B"]]){
    $("label"+id).textContent=id+" · "+(s?s.active.join(" / "):"Empty");
    lcd(s,"lcd"+id);
  }
  if(!last||!reference){$("differences").textContent="Load both boards first.";return}
  const a=atob(last.lcd),b=atob(reference.lcd);
  let pixels=0;
  for(let i=0;i<a.length;i++)pixels+=a[i]!==b[i];
  const line=s=>[s.ms+" ms",s.watts+" W","L "+s.network.L,"C "+s.network.C,"filter "+s.filter,
    "RF1 "+Number(s.bench.bias),s.writes+" writes"].join(" · ");
  $("differences").textContent="A  "+line(last)+"\nB  "+line(reference)+"\n"+pixels+" differing LCD pixels\n"+log;
}
async function setupReference(file){
  if(!last)throw Error("Start board A first");
  window.playing=true;abortBoth=false;
  try{
    render(await request({op:"run",value:false}));
    if(file)await second(null,file);
    else{
      for(const [side,variant] of [[1,"1graphic"],[2,"2auto"]])
        await second({op:"stage",side,variant,version:$("version").value});
      await second({op:"program",profile:last.name});
    }
    reference=await second({op:"run",value:false});
    const target=file?10500:700;
    while(!abortBoth&&reference.ms<target){
      reference=await second({op:"advance",ms:Math.min(target-reference.ms,file?250:40)});
      $("diffProgress").textContent="B · "+reference.ms+" ms";
    }
    showPair();$("diffProgress").textContent=abortBoth?"STOPPED":"READY";
  }finally{window.playing=false}
}
$("compareStock").onclick=()=>$("compareFile").click();
$("compareFile").onchange=e=>{
  const file=e.target.files[0];e.target.value="";
  if(file)queue(()=>setupReference(file));
};
$("compareAuto").onclick=()=>queue(()=>setupReference(null));
$("stopBoth").onclick=()=>abortBoth=true;
$("freeBoth").onclick=()=>queue(async()=>{
  try{if(reference)await second({op:"unload"})}finally{reference=null;showPair()}
});
document.querySelector('[data-tab="compare"]').addEventListener("click",()=>showPair());
$("runBoth").onclick=()=>queue(async()=>{
  if(!last||!reference)throw Error("Load both boards");
  const script=JSON.parse($("sequence").value);
  let total=0;
  if(!Array.isArray(script)||!script.length||script.length>500)throw Error("Expected 1–500 actions");
  for(const d of script){
    if(d.op==="wait"&&Number.isInteger(d.ms)&&d.ms>=0)total+=d.ms;
    else if(!actions.has(d.op)||d.sweep)throw Error("Use supported actions and constant loads");
  }
  if(total>120000)throw Error("Sequence too long");
  window.playing=true;abortBoth=false;
  let elapsed=0,log="",count=0;
  try{
    render(await request({op:"run",value:false}));
    reference=await second({op:"run",value:false});
    const baseline=[last.writes,reference.writes];
    const sample=async d=>{
      const states=await Promise.all([request(d),second(d)]);
      render(states[0]);reference=states[1];
      elapsed+=d.ms||0;
      const value=(s,n)=>[s.filter,s.network.L,s.network.C,+s.bench.bias,s.writes-baseline[n],s.watts].join("/");
      const a=value(last,0),b=value(reference,1);
      if(a!==b){
        count++;
        if(count<=80)log+=elapsed+" ms    "+a+"    "+b+"\n";
      }
      showPair(count+" different samples · filter/L/C/RF1/new writes/W · first 80\n"+log);
      $("diffProgress").textContent=elapsed+" ms";
    };
    for(const d of script){
      if(abortBoth)break;
      if(d.op==="wait"){
        for(let left=d.ms;left>0&&!abortBoth;left-=25)await sample({op:"advance",ms:Math.min(25,left)});
      }else await sample(d);
    }
    $("diffProgress").textContent=abortBoth?"STOPPED":"COMPLETE";
  }catch(e){$("diffProgress").textContent="ERROR";throw e}
  finally{
    window.playing=false;
    await Promise.allSettled([request({op:"release"}).then(render),second({op:"release"}).then(s=>reference=s)]);
  }
});
window.addEventListener("pagehide",()=>{if(reference)fetch("/api",{method:"POST",headers:secondHeaders,keepalive:true,body:JSON.stringify({op:"unload"})}).catch(()=>{})});
document.addEventListener("visibilitychange",()=>{if(document.hidden)abortBoth=true});
$("spiLink").onclick=()=>command("monitor",{line:"link",on:!last.bench.mixed.connected});
$("spiFan").onclick=()=>command("monitor",{line:"tach",on:!last.bench.mixed.tach});
$("railTest").onclick=()=>command("railtest",{level:$("railLevel").value});
drawCircuit(null);
