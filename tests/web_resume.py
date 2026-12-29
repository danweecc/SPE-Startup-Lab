"""Exercise local state and stock display settings in Chromium."""
from pathlib import Path
import sys,subprocess
from playwright.sync_api import sync_playwright

if __name__=="__main__":
    root=Path(__file__).resolve().parents[1]
    import tempfile,os
    temp=tempfile.TemporaryDirectory()
    proc=subprocess.Popen([sys.executable,"-u","web_lab.py","--port","0","--no-open",*(["--library",sys.argv[1]] if len(sys.argv)>1 else [])],
                          env=dict(os.environ,SPE_STATE_DIR=temp.name),cwd=root,stdout=subprocess.PIPE,text=True)
    try:
        url=next(line.split()[-1] for line in proc.stdout if "http://" in line)
        with sync_playwright() as w:
            browser=w.chromium.launch()
            page=browser.new_page(viewport=dict(width=1440,height=1024))
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(url)
            page.wait_for_selector("#left button")
            page.select_option("#library",label="1.3K-FA · 08_06_26_A_V3.pk2")
            page.wait_for_selector('[data-key="0"]:enabled')
            page.click('[data-key="0"]')
            page.wait_for_selector("#play:enabled")
            page.click("#play")
            def step(n):
                page.evaluate("async n=>{for(let i=0;i<n;i++)await command('advance',{ms:250})}",n)
            def key(n):
                page.click(f'[data-key="{n}"]')
                step(2)
            def light(id="lcd"):
                return page.evaluate("id=>getComputedStyle($(id)).filter",id)
            step(43)
            assert page.evaluate("last.bench.fan.length===4 && last.bench.fan.some(Boolean)")
            assert page.locator(".fanSpeed:visible").count()==2
            if os.environ.get("SPE_CAPTURE_DOCS"):
                page.locator("#case").screenshot(path=str(root/"docs/images/stock-fans.png"))
            angle=page.locator(".rotors svg.spinning").first.get_attribute("style")
            step(1)
            assert page.locator(".rotors svg.spinning").first.get_attribute("style")!=angle
            page.click('[data-tab="monitor"]')
            page.select_option("#paCurve","variable")
            page.select_option("#thermalModel","two")
            page.fill("#ambient","27")
            page.fill("#airflow","0.8")
            page.click("#applyThermal")
            step(1)
            assert page.evaluate("last.thermal.ambient===27 && last.thermal.airflow===0.8 && last.thermal.junction>0")
            for k in (17,16,16,16,16,17): key(k)
            assert page.evaluate("last.lines[0].includes('DISPLAY SETTINGS')")
            assert light()=="none"

            key(5)
            assert page.evaluate("last.backlight===15") and light()!="none"
            brightness=light()
            key(7)
            assert light()==brightness
            for _ in range(10):key(5)

            brightness=light()

            page.click("#lcdZoom")
            assert light("lcdLarge")==brightness
            page.keyboard.press("Escape")
            page.on("dialog",lambda dialog:dialog.accept())
            page.fill("#r","30")
            page.fill("#x","30")
            page.click('[data-tab="storage"]')
            stamp=page.evaluate("last.ms")
            page.click("#saveState")
            page.locator("#stateResult").filter(has_text="Saved locally").wait_for()
            page.reload()
            page.select_option("#library",label="1.3K-FA · 08_06_26_A_V3.pk2")
            page.wait_for_selector('[data-key="0"]:enabled')
            page.click('[data-tab="storage"]')
            page.click("#loadState")
            page.locator("#stateResult").filter(has_text="Restored").wait_for()
            assert page.evaluate("!last.running && last.lines[0].includes('DISPLAY SETTINGS') && last.ms")==stamp
            assert page.evaluate("last.thermal.variable && last.thermal.junction>0 && last.thermal.ambient===27 && last.thermal.airflow===0.8")
            assert page.input_value("#r")==page.input_value("#x")=="30"
            assert light()==brightness
            key(5)
            assert page.evaluate("last.backlight===4")
            key(6)
            key(17)
            page.click("#restart")
            page.locator("#play").filter(has_text="Pause").wait_for()
            page.click("#play")
            step(3)
            assert light()==brightness and page.evaluate("last.backlight===5")
            page.select_option("#library","-1000")
            page.wait_for_selector("#play:disabled")
            page.click('[data-key="0"]')
            page.wait_for_selector("#play:enabled")
            page.click("#play")
            step(5)
            assert page.evaluate("last.auto && last.bench.fan.some(Boolean)")
            assert page.locator("#localStates").is_hidden()
            page.click('[data-tab="monitor"]')
            page.select_option("#paCurve","variable")
            page.check("#rampDrive")
            page.click("#applyThermal")
            step(1)
            assert page.evaluate("last.thermal.ramp && last.thermal.variable")
            assert not errors,errors
            print("Stock LCD, zoom, contrast, resume, restart, stock and AUTO fans passed")
            browser.close()
    finally:
        proc.terminate()
        proc.wait()
        temp.cleanup()
