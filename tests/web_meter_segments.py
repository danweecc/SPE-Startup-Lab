"""Verify solid and dotted segment geometry on the bundled 1.3K AUTO LCD."""
from pathlib import Path
import sys,subprocess
from playwright.sync_api import sync_playwright

if __name__=="__main__":
    root=Path(__file__).resolve().parents[1]
    proc=subprocess.Popen([sys.executable,"-u","web_lab.py","--port","0","--no-open","--isolate",*(["--library",sys.argv[1]] if len(sys.argv)>1 else [])],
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
            assert page.is_disabled("#model") and not page.is_visible("#applyBoard")
            with page.expect_file_chooser():
                page.click("#upload")
            assert page.locator("#library option").count()==page.evaluate("packages.length")+2
            assert page.locator("#library optgroup").count()==5
            page.click("#help")
            assert page.is_visible("#guide ol")
            page.click("#close")
            page.select_option("#library","-1000")
            page.wait_for_selector('[data-key="0"]:enabled')
            assert page.evaluate("last.auto && !last.live && last.family===2")
            assert page.evaluate("last.active.every(n=>n.endsWith('@'+bundle))")
            page.click('[data-key="0"]')
            page.wait_for_selector("#play:enabled")
            page.click("#play")
            def step(n):
                page.evaluate("async n=>{for(let i=0;i<n;i++)await command('advance',{ms:250})}",n)
            def bars():
                import base64
                state=page.evaluate("({lcd:last.lcd,v:last.operating})")
                data=base64.b64decode(state["lcd"])
                v=state["v"]
                for row in (24,46):
                    for x in (39,93,147):
                        assert any(any(data[y*240+x:y*240+x+6]) for y in range(row,row+7))
                for top,value,limit in [(14,v["watts"],1300),(36,v["swrAnt"]-100,200)]:
                    filled=min(14,(14*value+limit//2)//limit)
                    for row in range(9):
                        for x in range(126):
                            cell,col=divmod(x,9)
                            expected=col<7 and (cell<filled or row%2==col%2==0)
                            assert bool(data[(top+row)*240+39+x])==expected,(top,cell,col,row)
            step(5)
            page.click('[data-key="13"]')
            step(6)
            page.fill("#freq","14.200")
            page.click("#transmit")
            # The signal changes band before TX. Wait for the physical
            # LCD page flip as well as the telemetry, bounded to 1.5 s.
            for _ in range(6):
                step(1)
                if page.evaluate("last.operating.mode===3 && atob(last.lcd).charCodeAt(14*240+40)>0"):
                    break
            bars()
            assert page.evaluate("last.operating.mode===3&&last.operating.watts>5")
            page.select_option("#lcdView","vector")
            assert page.locator("#lcdVector use").count()==23
            page.select_option("#lcdView","smooth")
            page.click('[data-key="12"]')
            step(3)
            assert page.evaluate("last.operating.page===1")
            page.click('[data-key="12"]')
            step(3)
            page.click("#transmit")
            step(8)
            page.fill("#r","85")
            page.click("#transmit")
            step(3)
            bars()
            assert page.evaluate("last.operating.swrAnt===170&&!last.operating.faults")
            assert not errors,errors
            browser.close()
    finally:
        proc.terminate()
        proc.wait()
