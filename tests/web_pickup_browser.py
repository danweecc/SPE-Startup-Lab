"""Run from the repo root with a screenshot directory and Playwright Chromium."""

from playwright.sync_api import sync_playwright
import sys, subprocess, pathlib

out = pathlib.Path(sys.argv[1])
out.mkdir(exist_ok=True, parents=True)
proc = subprocess.Popen(
    [sys.executable, "-u", "web_lab.py", "--port", "0", "--no-open", "--isolate"],
    stdout=subprocess.PIPE,
    text=True,
)
try:
    url = next(l.split()[-1] for l in proc.stdout if "http://" in l)
    with sync_playwright() as w:
        b = w.chromium.launch()
        page = b.new_page(viewport=dict(width=1440, height=990))
        page.set_default_timeout(12000)

        def wait(condition):
            for _ in range(120):
                if page.evaluate(condition):
                    return
                page.wait_for_timeout(100)
            raise AssertionError(
                (
                    condition,
                    page.evaluate("[last.pickup,last.ms,last.ptt,last.sequencing]"),
                )
            )

        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        try:
            page.goto(url)
            page.select_option("#library", "-1001")
            page.wait_for_selector("#pickupPanel")
            assert page.is_checked("#usePickup")
            assert page.evaluate('document.querySelector("#profile").value===last.name')
            page.click('[data-key="0"]')
            page.wait_for_timeout(1800)
            page.click('[data-key="13"]')
            page.wait_for_timeout(1800)
            page.fill("#rfFloor", "0.25")
            page.press("#rfFloor", "Tab")
            page.click("#transmit")
            wait("last?.pickup?.watts>0")
            page.click("#transmit")
            wait("last?.pickup?.notice===1")

            page.locator("#generator").screenshot(path=out / "generator.png")
            page.click("#transmit")
            wait("last?.pickup?.contacts===0 && !last.pickup.notice")
            page.fill("#rfFloor", "0")
            page.press("#rfFloor", "Tab")
            page.check("#rfIgnore")
            page.check("#failADC")
            page.click("#transmit")
            wait("last?.pickup?.watts>0 && !last.pickup.adc")
            page.click("#transmit")
            wait("last?.pickup?.notice===3")

            page.set_viewport_size(dict(width=390, height=844))
            page.wait_for_timeout(300)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            page.locator("#generator").screenshot(path=out / "mobile.png")
            page.click("#transmit")
            wait(
                "last.pickup.contacts===0 && !last.pickup.notice && !last.pickup.watts"
            )
            page.check("#failCounter")
            page.wait_for_selector("#blindPickup")
            page.set_viewport_size(dict(width=1440, height=990))
            page.click("#transmit")
            wait("last.pickup.watts===5 && last.pickup.contacts===3")
            page.click("#transmit")
            wait("(last.pickup.notice&9)===9 && last.pickup.permit===2")
            assert page.evaluate("last.pickup.command===null")
            page.locator("#generator").screenshot(path=out / "interlock.png")
            page.check("#disconnectGuard")
            wait("last.pickup.permit===0")
            page.click("#transmit")
            wait("!last.pickup.watts && last.pickup.quiet!=null")
            page.wait_for_timeout(450)
            assert page.evaluate(
                "last.pickup.command===null && last.pickup.contacts===3"
            )
            page.uncheck("#disconnectGuard")
            wait("last.pickup.contacts===0 && last.pickup.permit===4")
            page.uncheck("#failADC")
            page.uncheck("#failCounter")
            page.check("#sharedLoss")
            wait(
                "last.pickup.settings.shared_loss && last.pickup.settings.an4 && last.pickup.settings.counter"
            )
            page.click("#transmit")
            wait("last.pickup.watts===5 && (last.pickup.notice&16)")
            assert page.evaluate(
                "!last.pickup.ra14_low && !last.pickup.analog_inhibit && !last.pickup.counter && !last.pickup.adc"
            )
            page.locator("#generator").screenshot(path=out / "shared.png")
            page.click("#transmit")
            wait("last.pickup.active && (last.pickup.notice&8)")
            page.click("#transmit")
            wait("last.pickup.contacts===0 && !last.pickup.watts")
            assert not errors, errors
        finally:
            if errors:
                print(errors)
            b.close()
finally:
    proc.terminate()
    proc.wait()
