"""Optional live Chromium test. Build the AUTO guests first. No SPE images needed."""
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
            page.select_option("#lcdView","vector")
            assert page.is_visible("#lcd")
            page.click("#manager summary")
            page.click("[data-guest='1graphic']")
            page.click("[data-guest='2auto']")
            page.wait_for_selector("#program:enabled")
            page.select_option("#profile","08_06_26_A_V3.pk2")
            page.click("#program")
            page.wait_for_selector('[data-key="0"]:enabled')
            assert page.evaluate("!last.live && !last.running && last.ms===0")
            page.click('[data-key="0"]')
            page.wait_for_selector("#lcdVector",timeout=30000)
            page.click("#manager summary")
            panel=page.locator("#lcdVector")
            def wait(text):
                panel.filter(has_text=text).wait_for(timeout=25000)
            wait("STANDBY")
            wait("7.140")
            page.wait_for_timeout(3000)
            print("AUTO standby",page.inner_text("#speed"))
            page.click("#play")
            page.wait_for_timeout(700)
            assert not page.is_visible("#lcd")
            def capture(name):
                if "--screens" in sys.argv:
                    panel.screenshot(path=root/"docs/images"/("vector-"+name+".png"))
            capture("standby")
            page.click("#lcdVector")
            page.wait_for_selector("#lcdLargeVector")
            assert page.locator("#lcdLargeVector").text_content()==panel.text_content()
            if "--screens" in sys.argv:
                page.locator("#lcdLargeVector").screenshot(path=root/"docs/images/vector-large.png")
            page.keyboard.press("Escape")
            page.select_option("#lcdView","exact")
            assert page.is_visible("#lcd") and not panel.is_visible()
            raw=page.locator("#lcd").get_attribute("aria-label")
            page.select_option("#lcdView","vector")
            wait("STANDBY")
            page.select_option("#lcdView","exact")
            assert page.locator("#lcd").get_attribute("aria-label")==raw
            page.select_option("#lcdView","vector")
            page.click("#play")
            page.click('[data-key="17"]')
            wait("BEEP")
            capture("menu")
            page.click('[data-key="16"]')
            wait("START BIT")
            page.click('[data-key="12"]')
            wait("STANDBY")
            page.click('[data-key="13"]')
            wait("OPERATE")
            wait("36.0 V")
            page.click("#invert")
            capture("operate")
            page.click("[data-tab=compare]")
            page.click("#compareAuto")
            page.wait_for_selector("#lcdBVector",timeout=30000)
            page.wait_for_selector("#lcdAVector")
            assert not errors,errors
            print("Vector, zoom, LCD round trip, SET, OPERATE, inversion and comparison passed")
            browser.close()
    finally:
        proc.terminate()
        proc.wait()
