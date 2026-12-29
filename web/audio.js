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
  function playClicks(events){
    const first=events[0]?.[0];
    for(const [ms,on,off] of events){
      const at=ctx.currentTime+.005+(ms-first)/1000;
      for(const [count,release] of [[off,true],[on,false]]){
        if(!count)continue;
        const source=ctx.createBufferSource(),amp=ctx.createGain();
        source.buffer=impact(release);
        source.playbackRate.value=.95+.1*Math.random();
        amp.gain.value=Math.min(2.4,1.3*Math.sqrt(count));
        source.connect(amp).connect(bus);
        playing.add(source);
        source.onended=()=>{playing.delete(source);source.disconnect();amp.disconnect()};
        source.start(at+(release?0:.002));
      }
    }
  }
  function stop(){
    for(const osc of playing)osc.stop();
    playing.clear();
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
      bus=ctx.createGain();bus.gain.value=.055;bus.connect(ctx.destination);
    }
    if(ctx.state==="suspended")ctx.resume().catch(()=>{button.textContent="Enable audio"});
  }
  document.addEventListener("pointerdown",unlock,true);
  document.addEventListener("keydown",unlock,true);
  document.addEventListener("visibilitychange",()=>{if(document.hidden)stop()});
  clicks.onclick=()=>{
    mechanical=!mechanical;
    localStorage.setItem("relayClicks",mechanical?"on":"off");
    if(!mechanical)for(const source of playing)if(source.buffer)source.stop();
    show();
  };
  button.onclick=()=>{
    enabled=!enabled;
    localStorage.setItem("panelSound",enabled?"on":"off");
    if(enabled)unlock();else stop();
    show();
  };
  show();
  function update(a){
    if(board!==a?.board||a?.count<next){stop();board=a?.board;next=clickNext=0}
    if(!a)return;
    const fresh=a.events.slice(Math.max(0,next-a.count+a.events.length));
    next=a.count;
    const changes=a.clicks||[];
    const recent=changes.slice(Math.max(0,clickNext-(a.clickCount||0)+changes.length));
    clickNext=a.clickCount||0;
    if(!enabled||!ctx||ctx.state!=="running"||document.hidden)return;
    if(mechanical&&recent.length)playClicks(recent);
    for(const [start,finish,hz] of fresh){
      if(!(hz>=20&&hz<18000&&finish>start))continue;
      const osc=ctx.createOscillator(),gain=ctx.createGain();
      const at=Math.max(ctx.currentTime+.01,end+Math.max(0,Math.min(.32,(start-last)/1000)));
      const duration=Math.min(2,(finish-start)/1000),fade=Math.min(.004,duration/3);
      end=at+duration;last=finish;
      osc.frequency.value=hz;osc.type="sine";
      gain.gain.setValueAtTime(0,at);
      gain.gain.linearRampToValueAtTime(1,at+fade);
      gain.gain.setValueAtTime(1,end-fade);
      gain.gain.linearRampToValueAtTime(0,end);
      osc.connect(gain).connect(bus);playing.add(osc);
      osc.onended=()=>{playing.delete(osc);osc.disconnect();gain.disconnect()};
      osc.start(at);osc.stop(end);
    }
  }
  return {update};
})();
