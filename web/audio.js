"use strict";
// Only the primary board is audible. The firmware decides when a tone occurs.
const panelAudio=(()=>{
  const button=document.getElementById("sound");
  let ctx,bus,board,next=0,end=0,last=0,enabled=localStorage.getItem("panelSound")!=="off";
  const playing=new Set();
  const clicks=document.getElementById("clicks");
  let clickNext=0,mechanical=localStorage.getItem("relayClicks") !== "off";
  const samples=[];
  // Two damped impacts with a short spring resonance. Cache the samples so
  // a tuning burst requires no decoding, fetches or per-event synthesis.
  function impact(release){
    const i=Number(release);
    if(samples[i])return samples[i];
    const rate=ctx.sampleRate,b=ctx.createBuffer(1,Math.ceil(rate*.045),rate);
    const data=b.getChannelData(0);
    for(const [offset,weight] of [[0,1],[release ? .004 : .007,.48]]){
      for(let j=Math.round(offset*rate);j<data.length;j++){
        const t=j/rate-offset;
        const ring=Math.sin(2*Math.PI*(release?980:1430)*t);
        data[j]+=weight*((Math.random()*2-1)*Math.exp(-t*530)+.44*ring*Math.exp(-t*180));
      }
    }
    return samples[i]=b;
  }
  const fanSwitch=document.getElementById("fanAudio"),volume=document.getElementById("volume");
  fanSwitch.checked=localStorage.getItem("fanAudio")!=="off";
  volume.value=localStorage.getItem("panelVolume")??"70";
  const clips=new Map();
  let fan,wasLive;
  async function load(name){
    try{
      const res=await fetch("/sounds/"+name+".wav");
      if(res.ok)clips.set(name,await ctx.decodeAudioData(await res.arrayBuffer()));
    }catch{/* Use synthetic clicks and tones when recordings are unavailable. */}
  }
  function voice(name,at,level,rate=1){
    const source=ctx.createBufferSource(),amp=ctx.createGain();
    source.buffer=clips.get(name)||impact(name==="release");
    source.playbackRate.value=rate;
    amp.gain.value=level;
    source.connect(amp).connect(bus);
    playing.add(source);
    source.onended=()=>{playing.delete(source);source.disconnect();amp.disconnect()};
    source.start(at);
    return {source,amp};
  }
  function airflow(s){
    const rpm=fanSwitch.checked&&s?.live&&s.running?Math.max(0,...(s.bench?.fan||[])):0;
    if(!clips.has("fan"))return;
    const now=ctx.currentTime;
    if(rpm<60){
      if(fan){
        fan.amp.gain.setTargetAtTime(0,now,.025);
        fan.source.stop(now+.14);
        fan=null;
      }
      return;
    }
    const speed=Math.min(1,rpm/4000);
    if(!fan){
      fan=voice("fan",now,0);
      fan.source.loop=true;
    }
    fan.amp.gain.setTargetAtTime(.14*speed,now,.12);
    fan.source.playbackRate.setTargetAtTime(.65+.7*speed,now,.12);
  }
  function playClicks(events){
    const newest=events.at(-1)?.[0];
    let first,prev=-Infinity;
    for(const [ms,on,off,kind] of events){
      if(ms<newest-250||ms-prev<12)continue;
      first??=ms;prev=ms;
      voice(kind||(on?"key":"release"),ctx.currentTime+.005+(ms-first)/1000,
            Math.min(.85,.52*Math.sqrt(on+off)),.98+.04*Math.random());
    }
  }
  function stop(){
    for(const osc of playing)osc.stop();
    playing.clear();fan=null;
    end=last=0;
  }
  function show(){
    clicks.textContent=mechanical?"Relay clicks on":"Relay clicks off";
    clicks.setAttribute("aria-pressed",String(mechanical));
    button.textContent=enabled?"Sound on":"Sound off";
    button.setAttribute("aria-pressed",String(enabled));
  }
  function unlock(){
    if(!enabled)return;
    if(!window.AudioContext){button.textContent="Audio unavailable";return}
    if(!ctx){
      ctx=new AudioContext();
      bus=ctx.createGain();bus.gain.value=volume.value/100;
      const limiter=ctx.createDynamicsCompressor();
      limiter.threshold.value=-5;limiter.knee.value=3;
      bus.connect(limiter).connect(ctx.destination);
      "key release band band-release atu-a atu-b power-on power-off buzzer fan".split(" ").forEach(load);
    }
    if(ctx.state==="suspended")ctx.resume().catch(()=>{button.textContent="Enable audio"});
  }
  document.addEventListener("pointerdown",unlock,true);
  document.addEventListener("keydown",unlock,true);
  document.addEventListener("visibilitychange",()=>{if(document.hidden)stop()});
  volume.oninput=()=>{
    localStorage.setItem("panelVolume",volume.value);
    if(bus)bus.gain.setTargetAtTime(volume.value/100,ctx.currentTime,.01);
  };
  fanSwitch.onchange=()=>{
    localStorage.setItem("fanAudio",fanSwitch.checked?"on":"off");
    if(!fanSwitch.checked&&ctx)airflow(null);
  };
  clicks.onclick=()=>{
    mechanical=!mechanical;
    localStorage.setItem("relayClicks",mechanical?"on":"off");
    if(!mechanical)for(const source of playing)if(source.buffer&&!source.loop)source.stop();
    show();
  };
  button.onclick=()=>{
    enabled=!enabled;
    localStorage.setItem("panelSound",enabled?"on":"off");
    if(enabled)unlock();else stop();
    show();
  };
  show();
  function update(a,s){
    const powering=wasLive===false&&s?.live;
    const shutdown=wasLive&&s?.live===false&&board===a?.board;
    wasLive=s?.live;
    if(board!==a?.board||a?.count<next){stop();board=a?.board;next=clickNext=0}
    if(!a)return;
    const fresh=a.events.slice(Math.max(0,next-a.count+a.events.length));
    next=a.count;
    const changes=a.clicks||[];
    const recent=changes.slice(Math.max(0,clickNext-(a.clickCount||0)+changes.length));
    clickNext=a.clickCount||0;
    if(!enabled||!ctx||ctx.state!=="running"||document.hidden)return;
    airflow(s);
    if(mechanical&&powering)voice("power-on",ctx.currentTime+.005,.85);
    if(mechanical&&recent.length)playClicks(recent);
    for(const [start,finish,hz] of fresh){
      if(!(hz>=20&&hz<18000&&finish>start))continue;
      const sample=clips.get("buzzer"),gain=ctx.createGain();
      const osc=sample?ctx.createBufferSource():ctx.createOscillator();
      const at=Math.max(ctx.currentTime+.01,end+Math.max(0,Math.min(.32,(start-last)/1000)));
      const duration=Math.min(2,(finish-start)/1000),fade=Math.min(.004,duration/3);
      end=at+duration;last=finish;
      if(sample){
        osc.buffer=sample;osc.loop=true;osc.loopStart=.032;osc.loopEnd=.112;
        osc.playbackRate.value=hz/2000;
      }else osc.frequency.value=hz;
      const level=sample ? .26 : .14;
      gain.gain.setValueAtTime(0,at);
      gain.gain.linearRampToValueAtTime(level,at+fade);
      gain.gain.setValueAtTime(level,end-fade);
      gain.gain.linearRampToValueAtTime(0,end);
      osc.connect(gain).connect(bus);playing.add(osc);
      osc.onended=()=>{playing.delete(osc);osc.disconnect();gain.disconnect()};
      osc.start(at);osc.stop(end);
    }
    if(mechanical&&shutdown)voice("power-off",Math.max(ctx.currentTime,end)+.04,.85);
  }
  return {update};
})();
