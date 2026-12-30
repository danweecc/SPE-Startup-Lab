"""Optional Chromium regression with the stock June 2026 1.3K-FA."""
from pathlib import Path
import subprocess
import sys
from playwright.sync_api import sync_playwright

if __name__=="__main__":
    root=Path(__file__).resolve().parents[1]
    proc=subprocess.Popen([sys.executable,"-u","web_lab.py","--port","0","--no-open"],
                          cwd=root,stdout=subprocess.PIPE,text=True)
    try:
        url=next(line.split()[-1] for line in proc.stdout if "http://" in line)
        with sync_playwright() as w:
            browser=w.chromium.launch()
            page=browser.new_page(viewport=dict(width=1440,height=1024))
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(url)
            page.set_input_files("#file",root/"firmware/1.3K-FA/08_06_26_A_V3.pk2")
            page.wait_for_selector('[data-key="0"]:enabled')
            page.evaluate("()=>chain")
            assert page.evaluate("last?.name==='08_06_26_A_V3.pk2' && !last.live"),page.inner_text("#notice")
            page.click('[data-key="0"]')
            page.wait_for_selector("#play:enabled")
            def step(n):
                page.evaluate("async n=>{for(let i=0;i<n;i++)await command('advance',{ms:250})}",n)
            step(42)
            page.click('[data-tab="meters"]')
            assert page.input_value("#bridge")=="trim"
            for mode in ("response","detector","foldback","strong","combined"):
                page.select_option("#bridge",mode)
                page.evaluate("()=>chain")
                assert page.evaluate("last.stockSWR.response")==mode
            page.select_option("#loadMode","manual")
            page.fill("#freq","7.140")
            page.fill("#r","30")
            page.fill("#x","30")
            page.fill("#power","5")
            page.click('[data-key="9"]')
            step(2)
            page.click("#transmit")
            step(12)
            print(page.inner_text("#match"),page.evaluate("last.lines[7]"))
            assert page.is_disabled("#bridge")
            assert page.locator("#history path").count()==3
            assert page.evaluate("new Set(last.stockSWR.points.map(p=>p[6])).size>3")
            if len(sys.argv)>1:
                page.locator("#history").locator("..").screenshot(path=sys.argv[1])
            page.click("#transmit")
            step(2)
            assert page.is_enabled("#bridge")
            page.select_option("#bridge","unity")
            page.evaluate("()=>chain")
            assert page.evaluate("!last.stockSWR.trim && !last.stockSWR.points.length")
            assert not errors,errors
            browser.close()
    finally:
        proc.terminate()
        proc.wait()
