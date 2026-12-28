"""Regression checks for stock command evidence. No firmware required."""

import csv
import sys
from collections import Counter
from pathlib import Path

from board_profiles import auxiliary

root = Path(__file__).parent.parent / "hardware"


def load(name):
    with (root / (name + ".csv")).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def check():
    rows = load("route-times")
    assert len(rows) == 222
    for direction in ("7140", "back"):
        r = [x for x in rows if x["mode"] == "fine" and x["phase"] == direction]
        assert len({x["build"] for x in r}) == 37
        assert Counter(x["kind"] for x in r) == {
            "overlap": 13,
            "decoder": 6,
            "gap": 8,
            "direct": 10,
        }
        group = [x for x in r if x["kind"] == "overlap"]
        assert Counter((x["RF1"], x["RA7"]) for x in group) == {
            ("1", "0"): 6,
            ("0", "0"): 5,
            ("0", "1"): 2,
        }
        assert all(x["peer_RF0"] == x["RD6"] == x["K_OUT"] == "1" for x in group)
        assert all(20.6 < float(x["duration_ms"]) < 21.2 for x in group)
    for row in load("aux-outputs"):
        info = auxiliary(int(row["word"], 16))
        assert all(str(v) == row[k] for k, v in info.items())
        if row["step"] in ("ptt", "ptt2"):
            assert (info["relay1"], info["relay2"]) == (
                (1, 0) if row["step"] == "ptt" else (0, 1)
            )
        if row["tag23_routes"]:
            assert row["route"] in row["tag23_routes"].split()
    t = load("thermal-outputs")
    assert (
        sum(
            x["mode"] == "hotkey" and x["step"] == "operate" and x["RG13"] == "1"
            for x in t
        )
        == 30
    )
    print("PASS switching, AUX, PORT and thermal evidence")


def viewer(exe):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, executable_path=exe)
        p = b.new_page(viewport={"width": 1280, "height": 980})
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto((root / "route-view.html").resolve().as_uri())
        assert "21.10" in p.locator("#status").inner_text()
        p.screenshot(path=root / "route-view.png")
        assert (
            p.evaluate(
                """()=>{let n=0;for(let o of fw.options)for(let d of ph.options)for(let z of [true,false]){fw.value=o.value;ph.value=d.value;zoomed=z;draw();if(el("scope").innerHTML.includes("NaN")||document.querySelectorAll("#scope path").length!==16)throw Error(fw.value);n++}return n}"""
            )
            == 148
        )
        assert not errors, errors
        b.close()
        print("PASS 148 timeline views")


if __name__ == "__main__":
    check()
    if len(sys.argv) > 1:
        viewer(sys.argv[1])
