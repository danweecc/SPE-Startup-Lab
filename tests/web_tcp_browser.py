"""Run from the repo root with a screenshot directory and Playwright Chromium."""

import socket
from playwright.sync_api import sync_playwright
import sys, subprocess, pathlib

out = pathlib.Path(sys.argv[1])
out.mkdir(exist_ok=True, parents=True)
proc = subprocess.Popen(
    [sys.executable, "-u", "web_lab.py", "--port", "0", "--no-open"],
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
            page.click('[data-tab="wiring"]')
            page.click("#tcpToggle")
            wait("!!last.tcp")

            def connect(port):
                return socket.create_connection(("127.0.0.1", port), timeout=8)

            with connect(17332) as usb, connect(17334) as a, connect(17335) as radio2:
                wait("Object.values(last.tcp).every(Boolean)")
                a.sendall(bytes.fromhex("FE FE 00 A4 00 00 00 25 14 00 FD"))
                radio2.sendall(bytes.fromhex("FE FE 00 A4 00 00 00 10 07 00 FD"))
                usb.sendall(bytes.fromhex("55 55 55 55 55 01 80 80"))
                data = bytearray()
                while len(data) < 371:
                    chunk = usb.recv(371 - len(data))
                    assert chunk
                    data.extend(chunk)
                assert data[:3] == b"\xaa" * 3 and sum(
                    data[7:-2]
                ) % 65536 == int.from_bytes(data[-2:], "little")
                assert page.input_value("#serialView") == "hex"
                page.select_option("#serialView", "ascii")
                assert (
                    page.evaluate("serialAscii('46 41 3b 0d 0a 09 5c 00 fe ff')")
                    == r"FA;\r\n\t\\\x00\xFE\xFF"
                )
                wait(r"document.getElementById('serial').textContent.includes('\\x')")
                page.select_option("#serialView", "both")
                wait(
                    "document.getElementById('serial').textContent.split('\\n').length > 4"
                )
                assert page.evaluate("localStorage.getItem('serialView')") == "both"
                page.select_option("#serialView", "hex")
                print(page.inner_text("#tcpStatus"))
                page.locator("#wiring").screenshot(path=out / "tcp.png")
                a.close()
                wait("!last.tcp.CAT1 && last.tcp.USB && last.tcp.CAT2")
                page.click("#tcpToggle")
                wait("!last.tcp")
                assert not usb.recv(1)
            page.check("#rearEnable")
            page.check("#remoteEnable")
            page.click("#tcpToggle")
            wait("!!last.tcp && !('USB' in last.tcp)")
            with connect(17336) as remote, connect(17337) as antenna, connect(
                17339
            ) as aux:
                page.click('[data-key="13"]')
                page.wait_for_timeout(1500)
                radio = subprocess.Popen(
                    [sys.executable, "examples/virtual_radio.py", "--seconds", "1.5"],
                    stdout=subprocess.PIPE,
                    text=True,
                )
                try:
                    wait("last.ptt===1 && last.rear.drive_w>0")
                    page.locator("#wiring").screenshot(path=out / "rear.png")
                    radio.wait(timeout=10)
                    assert radio.returncode == 0
                    wait("!last.ptt && !last.enabled")
                finally:
                    if radio.poll() is None:
                        radio.kill()
                    radio.wait()
                page.click("#tcpToggle")
                wait("!last.tcp")
            # Verify both input formats with a real stock antenna controller.
            page.wait_for_function(
                "Array.from(document.querySelector('#library').options).some(o=>o.text.includes('09_11_21_B_V3'))"
            )
            idx = page.evaluate(
                "Array.from(document.querySelector('#library').options).find(o=>o.text.includes('09_11_21_B_V3')).value"
            )
            page.select_option("#library", idx)
            wait("!!last && !last.auto")
            page.click('[data-key="0"]')
            wait("last.live && last.ms>3300")
            page.click('[data-tab="wiring"]')
            page.select_option("#serialView", "both")
            page.select_option("#uart", "ANT")
            assert page.input_value("#sendFormat") == "hex"
            page.fill("#hex", "46 41 3B")
            page.click("#send")
            wait("last.bench.serial[3].length===41")
            first = page.evaluate("last.bench.serial[3]")
            assert bytes.fromhex(first).startswith(b"FA0")
            page.select_option("#sendFormat", "ascii")
            assert page.input_value("#lineEnding") == "none"
            page.fill("#asciiText", "FA;")
            page.press("#asciiText", "Enter")
            wait("last.bench.serial[3].length===83")
            assert page.evaluate("last.bench.serial[3]") == first + " " + first
            page.locator("#wiring").screenshot(path=out / "ascii-send.png")
            page.select_option("#sendFormat", "hex")
            assert page.input_value("#hex") == "46 41 3B"
            page.select_option("#sendFormat", "ascii")
            assert page.input_value("#asciiText") == "FA;"
            # Capture encoded sends without feeding arbitrary data to a guest.
            page.evaluate(
                "window.sent=[];window.origCommand=window.command;window.command=(op,data)=>{if(op==='serial')sent.push(data.hex);else return origCommand(op,data)}"
            )
            for ending, suffix in [
                ("none", ""),
                ("CR", " 0d"),
                ("LF", " 0a"),
                ("CRLF", " 0d 0a"),
            ]:
                page.select_option("#lineEnding", ending)
                page.fill("#asciiText", r" A\r ")
                page.click("#send")
                assert page.evaluate("sent.at(-1)") == "20 41 5c 72 20" + suffix
            for invalid in ("é", "a" * 127):
                page.fill("#asciiText", invalid)
                page.click("#send")
                assert page.evaluate("sent.length") == 4
                assert not page.locator("#asciiText").evaluate("el=>el.validity.valid")
            page.fill("#asciiText", "a" * 126)
            page.click("#send")
            assert page.evaluate("sent.at(-1).split(' ').length") == 128
            page.evaluate("window.command=window.origCommand")
            page.evaluate("command('unload')")
            page.reload()
            page.wait_for_function(
                "document.querySelector('#sendFormat').value==='ascii'"
            )
            assert page.input_value("#lineEnding") == "none"
            assert not errors, errors
        finally:
            if errors:
                print(errors)
            b.close()
finally:
    proc.terminate()
    proc.wait()
