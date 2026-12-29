"""Check the 5 W reading and both Smooth LCD variants in Chromium."""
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
            page.goto(url)
            page.wait_for_selector("#left button")
            assert page.locator("#model option").count()==5
            assert page.is_checked("#target") and not page.is_visible("#paChoice")
            assert page.input_value("#lcdView")=="smooth"
            assert page.is_disabled("#model")
            assert page.locator("#library option").count()==39
            name="08_06_26_A_V3.pk2"
            page.select_option("#library",label="1.3K-FA · "+name)
            page.wait_for_selector('[data-key="0"]:enabled')
            assert page.evaluate("!last.live && !last.running && last.ms===0 && !last.words")
            page.click('[data-key="0"]')
            page.wait_for_selector("#play:enabled")
            assert page.input_value("#model")=="2"
            page.evaluate("""async()=>{
                for(let i=0;i<42;i++)await command('advance',{ms:250});
                await command('signal',{khz:7140,watts:5,gain:12,port:1,ant:1,r:50,x:0,enabled:true,ptt:true});
                for(let i=0;i<6;i++)await command('advance',{ms:250});
            }""")
            assert page.evaluate("last.lines.join(' ').includes('5.0 W')")
            raw=page.evaluate("last.lcd")
            def capture(label):
                img=page.locator("#lcd").screenshot()
                if "--save" in sys.argv and label in ("aa","smooth"):
                    (root/"docs/images"/("standby-"+label+".png")).write_bytes(img)
                return img
            # An L at fractional pitch retains its square corner. Coverage
            # at the shared vertex adds up once, with no bright seam.
            assert page.evaluate("""()=>{
              const c=document.createElement('canvas');
              c.width=604;c.height=164;
              const ctx=c.getContext('2d');
              const bits=new Uint8Array(240*64);
              bits[0]=bits[1]=bits[240]=1;
              const f=squareLCD(ctx,String.fromCharCode(...bits),2.5,2,2,['#000000','#ffffff'],true);
              const at=(x,y)=>f.data[4*(y*c.width+x)];
              return at(2,2)===255 && at(4,3)===255 && at(3,4)===255 &&
                     at(4,4)===191 && at(5,4)===128 && at(5,5)===0;
            }""")
            assert page.is_checked("#antialias")
            aa=capture("aa")
            assert page.input_value("#panelStyle")=="silver"
            page.select_option("#panelStyle","classic")
            assert capture("classic")!=aa
            assert page.locator("#case").get_attribute("data-finish")=="classic"
            assert page.evaluate("localStorage.getItem('panel13')==='classic' && last.lcd") == raw
            page.select_option("#panelStyle","silver")
            assert capture("silver")==aa and page.evaluate("last.lcd")==raw
            page.uncheck("#antialias")
            assert capture("smooth")!=aa
            page.check("#antialias")
            assert capture("aa")==aa
            page.select_option("#lcdView","exact")
            assert page.is_disabled("#antialias")
            assert page.evaluate("last.lcd")==raw
            assert not errors,errors
            browser.close()
            print("5 W LCD and anti-alias toggle verified")
    finally:
        proc.terminate()
        proc.wait()
