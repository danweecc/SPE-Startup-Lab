"""Headless loopback-only LCD and read-only inspector smoke test."""

from check_unified_ui import (
    tempfile,
    Path,
    sync_playwright,
    Unified,
    new_workspace,
    Web,
    CombinedServer,
    threading,
    serve,
    sys,
)


def run(folder, writable=False):
    with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
        path = Path(td) / "station"
        new_workspace(path, 7)
        r = Unified(path, writable)
        r.features_on(1)
        r.frequency(14050)
        r.advance(180)
        snapshot = r.snapshot
        web = Web(0)
        server = CombinedServer(0, writable)
        stop = threading.Event()
        worker = threading.Thread(
            target=serve, args=(r, server, stop.is_set, web), daemon=True
        )
        worker.start()
        try:
            browser = pw.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page(viewport={"width": 1100, "height": 940})
            page.set_default_timeout(8000)
            errors = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.goto("http://" + web.host)
            page.wait_for_selector("#graphic:visible")
            for mode in (True, False):
                page.locator("#dark").set_checked(mode)
                page.wait_for_function(
                    "dark=>document.querySelector('#graphic').getContext('2d').getImageData(0,63,1,1).data[0]===(dark?23:185)",
                    arg=mode,
                )
                page.locator("#graphic").screenshot(
                    path=folder / ("dark.png" if mode else "light.png")
                )
            page.click("#prefPanel summary")
            assert page.locator("#storePrefs").is_disabled() != writable
            if writable:
                page.click("#copyTrim")
                assert page.input_value("#counterTrim") == "-1"
                page.click("#zeroTrim")
                assert page.input_value("#counterTrim") == "0"
                page.fill("#counterTrim", "1")
                page.fill("#tolerance", "3")
                page.check("#pcEnable")
                page.fill("#pcValue", "23")
                page.click("#storePrefs")
                page.wait_for_function("()=>state.prefs.levels['0']===23")
                page.wait_for_function("()=>state.prefs.tolerance===3")
                page.click("#bench summary")
                page.select_option("#src", "cat1")
                page.fill("#freq", "14099")
                page.fill("#measured", "14100")
                page.click("#drive")
                page.wait_for_function(
                    "()=>document.querySelector('#frequencyCheck').textContent.includes('within tolerance')"
                )
                page.click("#bench summary")
                page.wait_for_function(
                    "()=>document.querySelector('#trimLive').textContent.includes('Corrected 14101 kHz')"
                )
                page.locator("#counterTrim").locator("xpath=../..").screenshot(
                    path=folder / "counter-trim.png"
                )
                from check_counter_fit import REFS, injected

                page.click("#startFit")
                page.wait_for_function(
                    "async()=> (await call('monitor')).lab.calibration.running"
                )
                page.click("#bench summary")
                page.select_option("#catMode", "CW")
                for n, ref in enumerate(REFS, 1):
                    page.check("#ptt")
                    page.fill("#freq", str(ref))
                    page.fill("#measured", str(injected(ref, 8, r.mult)))
                    page.click("#drive")
                    page.wait_for_function(
                        "()=>document.querySelector('#fitProgress').textContent.includes('Stable gates: 5')"
                    )
                    page.uncheck("#ptt")
                    page.click("#drive")
                    page.wait_for_function(
                        "n=>document.querySelector('#fitProgress').textContent.includes(n+' accepted')",
                        arg=n,
                    )
                page.click("#bench summary")
                page.click("#stageFit")
                page.wait_for_function(
                    "()=>document.querySelector('#counterTrim').value==='8'"
                )
                page.wait_for_function(
                    "()=>document.querySelector('#trimPreview').textContent.includes('444.4 ppm')"
                )
                page.locator("#counterTrim").evaluate(
                    "e=>e.parentElement.parentElement.scrollIntoView({block:'center'})"
                )
                assert r.prefs["counter_trim"] == 1
                page.locator("#counterTrim").locator("xpath=../..").screenshot(
                    path=folder / "automatic-trim.png"
                )
                page.click("#clearFit")
                page.wait_for_function(
                    "async()=> !(await call('monitor')).lab.calibration.running"
                )
                page.select_option("#fitPolicy", index=1)
                page.click("#startFit")
                page.wait_for_function(
                    "()=>document.querySelector('#fitProgress').textContent.includes('Waiting for PTT')"
                )
                page.click("#bench summary")
                for j in range(12):
                    ref = (14100, 21200, 28500, 50100)[j % 4]
                    page.fill("#freq", str(ref))
                    page.fill("#measured", str(ref))
                    page.check("#ptt")
                    page.click("#drive")
                    page.wait_for_function(
                        "()=>document.querySelector('#fitProgress').textContent.includes('Stable gates: 8')"
                    )
                    page.uncheck("#ptt")
                    page.click("#drive")
                    page.wait_for_function(
                        "n=>document.querySelector('#fitProgress').textContent.includes(n+' accepted')",
                        arg=j + 1,
                    )
                page.click("#bench summary")
                page.click("#stageFit")
                page.wait_for_function(
                    "()=>Number(document.querySelector('#finePpm').value)<-10"
                )
                page.wait_for_function(
                    "()=>document.querySelector('#trimPreview').textContent.includes('Preview -')"
                )
                assert r.prefs["fine_ppm"] is None
                page.locator("#counterTrim").evaluate(
                    "e=>e.parentElement.parentElement.scrollIntoView({block:'center'})"
                )
                page.locator("#counterTrim").locator("xpath=../..").screenshot(
                    path=folder / "statistical-trim.png"
                )
                page.click("#clearFit")
                page.click("#radioTest")
                page.wait_for_selector('#radioTest[data-live="1"]')
                page.click("#radioTest")
                page.wait_for_selector('#radioTest[data-live="0"]')
                assert r.p.dispatch.baud == [0, 0]
            page.click("#memJump")
            page.wait_for_function("async()=> (await call('monitor')).lab.explorer===2")
            if writable:
                page.click('[data-edit="edit"]')
                page.wait_for_function("async()=> (await call('monitor')).lab.editing")
                page.click('[data-key="16"]')
                page.click('[data-key="17"]')
                page.click('[data-edit="plus10"]')
                page.click('[data-edit="discard"]')
            else:
                page.click("#browseLCD")
            page.wait_for_function("async()=> !(await call('monitor')).lab.explorer")
            page.click("#prefPanel summary")
            page.click("#viewer summary")
            for s in ["ant", "atu", "pc", "cal"]:
                page.select_option("#section", s)
                page.click("#readMemory")
                page.wait_for_function(
                    "s=>document.querySelector('#memory th')?.innerText===(s=='cal'?'Field':s=='pc'?'Input':'Scope') && document.querySelectorAll('#memory tr').length>(s=='atu'?100:5)",
                    arg=s,
                )
                print(s, page.locator("#memory tr").count())
                page.locator("#viewer").screenshot(path=folder / (s + ".png"))
            assert not errors and r.snapshot == snapshot and not r.pages.trace, errors
            browser.close()
        finally:
            stop.set()
            worker.join(5)


if __name__ == "__main__":
    run(Path(sys.argv[1]), "--write" in sys.argv)
