"""Browser smoke test with a local stock 1.3K image supplied as argv[1]."""

from pathlib import Path
import sys,subprocess
from playwright.sync_api import sync_playwright

if __name__=="__main__":
    root=Path(__file__).resolve().parents[1]
    proc=subprocess.Popen([sys.executable,"-u","web_lab.py","--port","0","--no-open","--isolate"],
                          cwd=root,stdout=subprocess.PIPE,text=True)
    try:
        url=next(line.split()[-1] for line in proc.stdout if "http://" in line)
        with sync_playwright() as w:
            browser=w.chromium.launch()
            page=browser.new_page(viewport=dict(width=1440,height=1024))
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.add_init_script("""
                window.played=[];
                window.clickSounds=0;
                const original=AudioBufferSourceNode.prototype.start;
                AudioBufferSourceNode.prototype.start=function(t){
                  if(this.loop)played.push([this.playbackRate.value*2000,this.context.state,"sample"]);
                  else if(this.buffer.duration>2)window.fans=(window.fans||0)+1;
                  else clickSounds++;
                  return original.call(this,t);
                };
                const start=OscillatorNode.prototype.start;
                OscillatorNode.prototype.start=function(t){
                  played.push([this.frequency.value,this.context.state]);
                  return start.call(this,t);
                };
            """)
            page.goto(url)
            assert not page.is_checked("#fanAudio")
            page.check("#fanAudio")
            for width in (1440,920,768,430,390,320):
                page.set_viewport_size(dict(width=width,height=900))
                page.evaluate("""()=>{
                    const box=document.getElementById("source");
                    const feedback=document.getElementById("feedback");
                    const generator=document.getElementById("generator");
                    const pos=()=>["rf","ptt","sequence"].map(id=>{
                        const r=document.getElementById(id).getBoundingClientRect();
                        const g=generator.getBoundingClientRect();
                        return [r.x-g.x,r.y-g.y];
                    });
                    for(const hidden of [true,false]){
                        document.getElementById("sequenceRow").hidden=hidden;
                        let initial;
                        for(const label of ["RF OFF","RF ON \u00b7 PTT 1","WAITING FOR TX",
                                            "OVERDRIVE SEEN \u00b7 RF OFF \u00b7 PTT 2","RF OFF"]){
                            box.textContent=label;
                            feedback.textContent=label==="RF OFF"?"Exciter off":"Input 15.0 W / ALC 1.25 V / ADC clipped";
                            const now=JSON.stringify(pos());
                            initial??=now;
                            if(initial!==now||box.scrollWidth>box.clientWidth||
                               generator.scrollWidth>generator.clientWidth)
                                throw Error(innerWidth+"px "+label+" "+initial+" -> "+now);
                        }
                    }
                }""")
            page.set_viewport_size(dict(width=1440,height=1024))
            page.click("#sound")
            page.click("#sound")
            assert page.get_attribute("#clicks","aria-pressed")=="true"
            page.click("#clicks")
            page.reload()
            assert page.is_checked("#fanAudio")
            assert page.get_attribute("#clicks","aria-pressed")=="false"
            page.click("#clicks")
            page.set_input_files("#file",sys.argv[1])
            page.wait_for_selector('[data-key="0"]:enabled')
            assert page.is_enabled("#efhw") and page.is_enabled("#s1p")
            assert page.is_disabled("#transmit")
            page.set_input_files("#sample",root/"web/sweeps/EFHW.s1p")
            page.evaluate("()=>chain")
            assert page.inner_text("#sweepName")=="EFHW.s1p",page.inner_text("#notice")
            page.click("#efhw")
            page.evaluate("()=>chain")
            assert not page.evaluate("last.live")
            page.click('[data-key="0"]')
            page.wait_for_selector("#play:enabled")
            def step(n):
                page.evaluate("async n=>{for(let i=0;i<n&&last.live;i++)await command('advance',{ms:250})}",n)
            step(40)
            assert page.is_checked("#useSweep") and "EFHW" in page.inner_text("#sweepName")
            page.evaluate("""async()=>{
                await command('signal',{ant:1,sweep:true,khz:7140,watts:5,port:1,
                    enabled:true,ptt:true,r:50,x:0});
                if(!last.enabled||!last.ptt)throw Error('EFHW signal was not applied');
                await command('advance',{ms:100});
                await command('release');
            }""")
            assert page.evaluate("last.live && !last.enabled && !last.ptt")
            print("Startup click samples",page.evaluate("clickSounds"))
            assert page.evaluate("clickSounds>0 && last.audio.clickCount>0")
            page.click("#clicks")
            page.evaluate("clickSounds=0")
            for mute in (False,True):
                if mute:
                    page.click("#sound")
                    page.click("#restart")
                    page.evaluate("()=>chain")
                    step(40)
                page.evaluate("played.length=0")
                off=page.locator('[data-key="10"]')
                off.click()
                step(14)
                assert page.evaluate("last.live"),"short OFF tap caused shutdown"
                if mute:
                    off.focus()
                    page.keyboard.down("Space")
                    page.wait_for_timeout(1150)
                    page.keyboard.up("Space")
                else:
                    off.click(delay=1150)
                step(20)
                assert not page.evaluate("last.live"),page.evaluate("[last.lines,last.ms,last.audio.board]")
                assert page.is_enabled("#efhw") and page.is_enabled("#s1p")
                assert page.evaluate("clickSounds===0")
                tones=page.evaluate("played")
                print(mute,len(tones))
                if not mute:assert sum(len(t)==3 for t in tones)>=10
                assert not tones if mute else len(tones)>=10 and all(t[1]=="running" for t in tones)
            page.uncheck("#target")
            page.select_option("#model","1")
            page.set_input_files("#file",sys.argv[1])
            page.wait_for_selector("#targetInfo:visible")
            assert page.input_value("#model")=="1"
            assert page.evaluate("last.wiring==='2K-FA'&&last.active[0].endsWith('.pk2')")
            page.click("#restart")
            page.evaluate("()=>chain")
            assert page.evaluate("last.wiring==='2K-FA'&&last.active[0].endsWith('.pk2')")
            page.click("#sound")
            page.evaluate("""()=>{
                window.fans=0;
                const state={live:true,running:true,bench:{fan:[1500,0,0,0]}};
                panelAudio.update(last.audio,state);
                panelAudio.update(last.audio,state);
                panelAudio.update(last.audio,{...state,running:false});
            }""")
            assert page.evaluate("fans===1")
            assert not errors,errors
            browser.close()
    finally:
        proc.terminate()
        proc.wait()
