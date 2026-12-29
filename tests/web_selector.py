"""Exercise a configured local library in Chromium."""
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
            assert page.locator("#target option").all_text_contents()==["Auto-match","Manual"]
            assert page.input_value("#lcdView")=="smooth"
            assert page.is_disabled("#model")
            assert page.locator("#library option").count()==38
            name="08_06_26_A_V3.pk2"
            page.click("#upload")
            assert page.locator("#packageList option").count()==37
            page.select_option("#packageList",label="1.3K-FA · "+name)
            page.click("#loadPackage")
            page.wait_for_selector('[data-key="0"]:enabled')
            assert page.evaluate("!last.live && !last.running && last.ms===0 && !last.words")
            page.click('[data-key="0"]')
            page.wait_for_selector("#play:enabled")
            assert page.input_value("#model")=="2"
            page.wait_for_timeout(4000)
            print("Stock startup",page.inner_text("#speed"))
            assert "× real time" in page.inner_text("#speed")
            page.click("#transmit")
            page.locator("#transmit").filter(has_text="Release").wait_for()
            assert page.evaluate("last.enabled && last.ptt===1")
            page.fill("#freq","")
            page.click("#transmit")
            page.locator("#transmit").filter(has_text="Transmit").wait_for()
            assert page.evaluate("!last.enabled && !last.ptt")
            assert page.is_checked("#rf") and page.is_checked("#ptt")
            page.fill("#freq","7.140")
            page.uncheck("#rf")
            page.click("#transmit")
            page.locator("#transmit").filter(has_text="Release").wait_for()
            assert page.evaluate("!last.enabled && last.ptt===1")
            page.click("#transmit")
            page.locator("#transmit").filter(has_text="Transmit").wait_for()
            assert not page.is_checked("#rf") and page.is_checked("#ptt")
            page.click("#play")
            page.locator("#speed").filter(has_text="Paused").wait_for()
            page.select_option("#target","manual")
            page.select_option("#model","1")
            assert page.evaluate("last.family===2")
            page.on("dialog",lambda d:d.accept())
            page.click("#reloadPackage")
            page.wait_for_selector("#targetInfo:visible")
            assert page.input_value("#model")=="1"
            assert page.evaluate("last.wiring==='2K-FA'&&last.active[0].endsWith('.pk2')")
            page.select_option("#target","auto")
            page.click("#reloadPackage")
            page.wait_for_selector("#targetInfo",state="hidden")
            assert page.input_value("#model")=="2"
            page.select_option("#target","manual")
            page.click("#unload")
            page.wait_for_selector("#unload:disabled")
            assert page.locator("#library option").count()==38
            assert not errors,errors
            print("Five models, 37 packages, two matching modes, automatic load, manual reload and unload passed")
            browser.close()
    finally:
        proc.terminate()
        proc.wait()
