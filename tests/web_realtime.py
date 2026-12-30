"""Time wall-clock progress in one foreground Chromium tab."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import subprocess,sys

def measure(page,label,seconds=6):
    def sample():
        return page.evaluate("[performance.now(),last.ms,last.operating?.mode,last.watts]")
    page.wait_for_timeout(700)
    start=sample()
    page.wait_for_timeout(seconds*1000)
    end=sample()
    elapsed=end[0]-start[0]
    simulated=end[1]-start[1]
    print(label,round(simulated/elapsed,3),simulated,round(elapsed),end[2:],flush=True)
    assert simulated>0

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
            name="08_06_26_A_V3.pk2"
            if "--stock" in sys.argv:
                page.select_option("#library",label="1.3K-FA · "+name)
            elif "--current" not in sys.argv:
                page.select_option("#library","-1000")
            else:
                page.click("#manager summary")
                page.click("[data-guest='1graphic']")
                page.click("[data-guest='2auto']")
                page.wait_for_selector("#program:enabled")
                page.select_option("#profile",name)
                page.click("#program")
                page.click("#manager summary")
            page.click('[data-key="0"]:enabled')
            page.wait_for_selector("#play:enabled")
            if "--stock" in sys.argv:page.wait_for_timeout(11000)
            measure(page,"standby")
            page.click("#transmit")
            page.locator("#transmit").filter(has_text="Release").wait_for()
            measure(page,"PTT + RF")
            page.click("#transmit")
            page.locator("#transmit").filter(has_text="Transmit").wait_for()
            if "--stock" not in sys.argv:
                page.select_option("#lcdView","vector")
                measure(page,"vector")
            assert not errors,errors
            browser.close()
    finally:
        proc.terminate()
        proc.wait()
