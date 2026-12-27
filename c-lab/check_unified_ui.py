"""Temporary LAB-only SPE-dash and local panel integration. No port discovery."""

import os, sys, time, tempfile, socket, threading, subprocess
from pathlib import Path
from unified import Unified, new_workspace, CombinedServer, serve
from dashboard import Web
from playwright.sync_api import sync_playwright


def check(exe, output, capture=None):
    with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
        path = Path(td) / "ui.db"
        new_workspace(path, 6)
        r = Unified(path, True)
        serial = capture == "serial"
        if serial:
            from serial_stress import traffic

            traffic(r)
            step = r.step

            def with_cat():
                if r.time % 10 == 0:
                    for ch, f in enumerate((7140, 14050)):
                        r.p.dispatch.incoming[ch].extend(f"FA{f * 1000:011d};".encode())
                step()

            r.step = with_cat
        if capture == "poll":
            from irq_bench import polling

            polling(r)
        web = Web(17333 if capture == "config" else 0)
        server = CombinedServer(17332, True)
        stop = threading.Event()
        worker = threading.Thread(
            target=serve, args=(r, server, stop.is_set, web), daemon=True
        )
        worker.start()
        proc = None
        try:
            browser = pw.chromium.launch(channel="msedge", headless=True)
            panel = browser.new_page(viewport={"width": 1080, "height": 1100})
            errors = []
            panel.on("pageerror", lambda e: errors.append(str(e)))
            panel.goto("http://" + web.host)
            panel.locator("#bench summary").click(timeout=8000)
            panel.fill("#freq", "14050")
            panel.click("#drive")
            panel.locator("#mode").filter(has_text="STANDBY").wait_for(timeout=8000)
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                port = s.getsockname()[1]
            # The default 1 s standby poll can miss the short virtual carrier.
            (Path(td) / "server.json").write_text('{"pollMs":{"standby":75,"tx":50}}')
            proc = subprocess.Popen(
                [
                    str(exe.resolve()),
                    "--config",
                    str(Path(td) / "server.json"),
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                    "--serial",
                    "LAB",
                ],
                cwd=td,
            )
            deadline = time.monotonic() + 15
            while server.mode != "clock":
                if time.monotonic() > deadline or proc.poll() is not None:
                    raise RuntimeError("LAB2 missing")
                time.sleep(0.02)
            dash = browser.new_page(viewport={"width": 1440, "height": 960})
            dash.route(
                "**/api/ports*",
                lambda route: route.fulfill(
                    json=dict(
                        current="LAB",
                        ports=[dict(path="LAB", label="LAB", present=True)],
                        note="",
                    )
                ),
            )
            dash.on("pageerror", lambda e: errors.append(str(e)))
            dash.goto(f"http://127.0.0.1:{port}/")
            dash.get_by_text("ONLINE", exact=True).first.wait_for(timeout=12000)
            if capture == "config":
                page = browser.new_page(viewport={"width": 1150, "height": 1030})
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(f"http://127.0.0.1:{port}/lab3.html")

                def wait_for(text):
                    try:
                        page.locator("#message").filter(has_text=text).wait_for(
                            timeout=32000
                        )
                    except Exception:
                        print(page.locator("#message").inner_text(), errors)
                        raise

                original = r.snapshot[2]
                page.click("#read")
                wait_for("Snapshot received")
                page.fill("#lookup", "14050")
                assert "slot" in page.locator("#window").inner_text()
                page.fill("#value", "14150")
                page.click("#direct")
                wait_for("14150 kHz")
                page.fill("#value", "0")
                page.click("#direct")
                wait_for("14050 kHz")
                page.locator("#basic summary").click()
                page.screenshot(path=str(output / "antenna.png"), full_page=True)
                page.locator("#basic summary").click()
                with page.expect_download() as dl:
                    page.click("#save")
                file = Path(td) / "saved.json"
                dl.value.save_as(file)
                page.select_option("#set-beep", "1")
                page.select_option("#cat2baud", "4800")
                page.click("#preview")
                wait_for("Review")
                page.screenshot(path=str(output / "settings.png"), full_page=True)
                page.click("#apply")
                wait_for("Verified")
                assert original != r.snapshot[2]
                page.select_option("#source", "memory")
                page.fill("#ind", "73")
                page.fill("#cap", "915")
                page.select_option("#side", "1")
                page.click("#preview")
                wait_for("Review")
                page.click("#apply")
                wait_for("Verified")
                assert "915" in page.locator("#record").inner_text()
                page.select_option("#source", "file")
                page.set_input_files("#load", file)
                page.click("#preview")
                wait_for("Review")
                page.click("#apply")
                wait_for("Verified")
                assert not errors and original == r.snapshot[2] and r.mode == "STANDBY"
                dash.get_by_text("ONLINE", exact=True).first.wait_for(timeout=8000)
                print("Verified live edit and backup restore", r.snapshot[1])
                panel.locator("#combined details summary").first.click()
                panel.click("#modelOn")
                panel.locator("#paMonitor").filter(has_text="Supply").wait_for(
                    timeout=10000
                )
                panel.click("#keyPTT")
                panel.locator("#paMonitor").filter(has_text="PA BYPASS").wait_for(
                    timeout=8000
                )
                time.sleep(1)
                assert (
                    r.mode == "STANDBY_TX"
                    and not r.pa.output["watts"]
                    and not r.pa.output["bias"]
                )
                print("Through path", r.pa.output)
                (output / "through.pbm").write_bytes(
                    b"P4\n240 64\n" + r.display_bitmap()
                )
                dash.screenshot(path=str(output / "through-dash.png"))
                panel.click("#unkeyPTT")
                panel.locator("#mode").filter(has_text="STANDBY ").wait_for(
                    timeout=8000
                )
                return
            panel.click("#search", timeout=5000)
            panel.locator("#result").filter(has_text="ATU saved").wait_for(
                timeout=10000
            )
            dash.get_by_text("GO OPERATE", exact=True).first.click(timeout=5000)
            panel.locator("#mode").filter(has_text="OPERATE").wait_for(timeout=7000)
            panel.locator("#combined details summary").first.click()
            panel.click("#modelOn")
            panel.locator("#paMonitor").filter(has_text="Supply").wait_for(
                timeout=10000
            )
            panel.click("#keyPTT")
            panel.locator("#paMonitor").filter(has_text="Bias on").wait_for(
                timeout=10000
            )
            panel.locator("#mode").filter(has_text="TX").wait_for(timeout=7000)
            time.sleep(1.5)
            dash.get_by_text("ONLINE", exact=True).first.wait_for(timeout=3500)
            print(
                "dashboard", ascii(dash.locator("body").inner_text()[:380]), flush=True
            )
            if os.environ.get("SPE_LAB_TELEMETRY") == "1":
                panel.locator("#graphic").wait_for(state="visible", timeout=3500)
                assert r.get(135) > 1 and r.get(136) > 0 and r.get(135) > r.get(136), (
                    r.get(135),
                    r.get(136),
                )
                (output / "live.pbm").write_bytes(b"P4\n240 64\n" + r.display_bitmap())
            dash.screenshot(path=str(output / "dash.png"))
            panel.screenshot(path=str(output / "panel.png"))
            assert (
                "TUNE DONE" in dash.locator("body").inner_text()
                and not errors
                and r.mode == "TX"
                and not r.info()["PA"]
                and worker.is_alive()
            ), errors
            print(r.info())
            if capture:
                import json

                panel.set_default_timeout(7500)
                start = time.perf_counter()
                t0 = r.time
                tick = r.m.irqs[0]
                writes = r.m.writes
                frames = len(r.m.tx[1])
                panel.select_option("#faultKind", "both_pulse")
                panel.click("#inject")
                panel.get_by_text("Protection history", exact=True).click()
                if capture in ("irq", "serial"):
                    panel.locator("#irqEvents").filter(has_text="SWR IRQ").wait_for()
                time.sleep(2)
                if r.get(134) and r.mode == "FAULT":
                    (output / "warning.pbm").write_bytes(
                        b"P4\n240 64\n" + r.display_bitmap()
                    )
                result = dict(
                    mode=capture,
                    wall_s=time.perf_counter() - start,
                    sim_ms=r.time - t0,
                    timer=r.m.irqs[0] - tick,
                    lcd=r.m.writes - writes,
                    bytes=len(r.m.tx[1]) - frames,
                    state=r.mode,
                    telemetry=r.get(135),
                    full=r.get(136),
                    history=r.protection_history(),
                )
                if os.environ.get("SPE_LAB_TELEMETRY") == "1":
                    assert 0 < result["full"] < result["telemetry"], result
                assert result["state"] == (
                    "FAULT" if capture in ("irq", "serial") else "TX"
                ), result
                assert result["history"]["count"] == (
                    2 if capture in ("irq", "serial") else 0
                ), result
                assert worker.is_alive() and not errors and not r.info()["PA"]
                dash.get_by_text("ONLINE", exact=True).first.wait_for(timeout=3500)
                if serial:
                    result.update(
                        cat=[r.get(35), r.get(36)],
                        cat_tx=[len(t) for t in r.p.tx],
                        watchdog=r.info()["watchdog"],
                    )
                    assert (
                        result["cat"] == [14050, 7140]
                        and any(result["cat_tx"])
                        and not any(result["watchdog"])
                    ), result
                (output / (capture + ".json")).write_text(json.dumps(result, indent=2))
                panel.locator("#irqEvents").scroll_into_view_if_needed()
                panel.screenshot(
                    path=str(output / (capture + "-panel.png")), full_page=True
                )
                dash.screenshot(path=str(output / (capture + "-dash.png")))
                browser.close()
                return
            panel.click("#unkeyPTT")
            panel.locator("#mode").filter(has_text="OPERATE").wait_for(timeout=8000)
            panel.click("#inject")
            panel.locator("#mode").filter(has_text="FAULT LOW").wait_for(timeout=8000)
            assert not errors and r.mode == "FAULT" and not r.info()["PA"], (
                errors,
                r.info(),
            )
            browser.close()
        finally:
            if proc is not None:
                proc.terminate()
                proc.wait(timeout=5)
            stop.set()
            worker.join(5)
            print("final state", r.info(), r.p.report(), r.get(135), r.get(136))


if __name__ == "__main__":
    check(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:])
