"""Smoke test the local CPU2 inputs and capture the actual emulated LCD."""

import sys
import tempfile
import threading
from pathlib import Path

from dashboard import Web
from playwright.sync_api import sync_playwright
from unified import CombinedServer, Unified, new_workspace, serve


def check(folder):
    with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
        path = Path(td) / "station"
        new_workspace(path, 7)
        r = Unified(path, False, strict="--strict" in sys.argv)
        r.features_on(1)
        r.frequency(14050)
        r.advance(180)
        web = Web(0)
        server = CombinedServer(0, False)
        stop = threading.Event()
        worker = threading.Thread(
            target=serve, args=(r, server, stop.is_set, web), daemon=True
        )
        worker.start()
        try:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1100, "height": 1040})
            page.set_default_timeout(15000)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto("http://" + web.host)
            page.wait_for_selector("#graphic:visible")
            page.get_by_text("PA model and fault tests", exact=True).click()
            page.check("#railGuard")
            page.click("#modelOn")
            page.click("#peerBoard summary")
            page.fill("#peerHeat", "150")
            page.click("#applyPeer")
            page.wait_for_function(
                "()=>document.querySelector('#peerReadout').textContent.includes('OC1 314')"
            )
            if r.strict:
                for fault in ("high", "normal"):
                    page.select_option("#pinFault", fault)
                    page.click("#pinApply")
                    page.wait_for_function(
                        "s=>document.querySelector('#pinState').textContent.includes('Override '+s)",
                        arg=fault,
                    )
            page.locator("#peerBoard").screenshot(path=folder / "cpu2-controls.png")
            page.select_option("#peerTach", "14")
            page.click("#applyPeer")
            page.wait_for_function(
                "()=>document.querySelector('#peerReadout').textContent.includes('tach loss')"
            )
            page.wait_for_function(
                "async()=> (await call('monitor')).lab.mode==='FAULT'"
            )
            page.wait_for_function(
                "async()=> (await call('monitor')).lab.ms>=" + str(r.time + 240)
            )
            # The fast reserved alert page precedes the detailed fault frame.
            page.wait_for_function("""()=>{
              const c=document.querySelector('#graphic').getContext('2d');
              const row=c.getImageData(0,44,240,7).data;
              return row.some((v,i)=>i%4===0 && v<50);
            }""")
            page.locator("#graphic").screenshot(path=folder / "fan-fault.png")
            assert not errors and not r.pages.trace, errors
            print(r.board_status())
            browser.close()
        finally:
            stop.set()
            worker.join(5)


if __name__ == "__main__":
    check(Path(sys.argv[1]))
