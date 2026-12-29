"""Optional live Chromium test. Build the AUTO guests first. No SPE images needed."""
from pathlib import Path
import sys,subprocess
from playwright.sync_api import sync_playwright

if __name__=="__main__":
    root=Path(__file__).resolve().parents[1]
    from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
    from functools import partial
    from threading import Thread
    public=root.parent/"SPE-dash"/"public"
    assert (public/"vector.js").read_bytes()==(root/"web"/"vector.js").read_bytes()
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(public)))
    Thread(target=server.serve_forever,daemon=True).start()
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
            page.select_option("#vectorLayout","classic")
            wait("ATU SWR")
            page.select_option("#vectorLayout","large")
            wait("7.140")
            page.click("[data-tab=meters]")
            page.fill("#dashPort",str(server.server_port))
            with page.expect_popup() as event:
                page.click("#sendPanel")
            dash=event.value
            dash.on("pageerror",lambda e:errors.append(str(e)))
            dash.locator("#panelVector").filter(has_text="7.140").wait_for(timeout=16000)
            assert dash.evaluate("decodeSP('A'.repeat(92))===undefined")
            page.click("#sendPanel")
            page.click("#enterSetting")
            wait("BEEP")
            page.click("#enterSetting")
            wait("EDIT")
            page.click('#editKeys [value="16"]')
            wait("ON")
            page.click("#enterSetting")
            wait("SAVE?")
            page.click('#editKeys [value="12"]')
            wait("OFF")
            page.click("#enterSetting")
            wait("EDIT")
            page.click('#editKeys [value="16"]')
            wait("ON")
            page.click("#enterSetting")
            wait("SAVE?")
            page.click("#enterSetting")
            wait("STANDBY")
            page.wait_for_timeout(1000)
            page.click("#restart")
            page.evaluate("()=>chain")
            wait("STANDBY")
            page.click("#enterSetting")
            wait("BEEP")
            assert "ON" in panel.text_content(),panel.text_content()
            page.click('#editKeys [value="12"]')
            wait("STANDBY")
            page.click('[data-key="9"]')
            page.locator("#match").filter(has_text="Best").wait_for(timeout=16000)
            assert page.locator("#history circle").count()>0
            assert not errors,errors
            print("Layouts, live virtual USB to SPE-dash, settings review/cancel and ATU plot passed")
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        proc.terminate()
        proc.wait()
