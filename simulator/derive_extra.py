import json
import sys
from pathlib import Path

import cal_drive
import cal_timer
import cal_trace
import guard_cal
import guard_heat
import guard_map
from flash import stock_catalog, load


def locations(i, n):
    # tx, operate, screen, dispatch, fault, SWR reload PC, MAX PC, mirror
    additions = {
        37: (0x376, 0x372, 0x459, 0xDF24, 0x398, 0x2F18, 0x6AD4, 0x3B9),
        31: (895, 891, 1125, 0xE354, 928, 0x2F30, 0x7064, 961),
        34: (966, 960, 1229, 0x107C4, 1012, 0x3274, 0x75DC, 1051),
        35: (966, 960, 1229, 0x10750, 1012, 0x3274, 0x75CC, 1051),
        36: (948, 942, 1217, 0x10930, 1000, 0x3214, 0x725C, 1039),
    }
    # Early 2K builds. The 2012 G/I/Jq/B group shares these CPU1
    # locations including the alarm dispatch address.
    if 38 <= i <= 44:
        from rf_layout import layout
        image = stock_catalog()[i]["images"][0]
        r = layout(image["sha"])
        group = 0 if i == 38 else 1 if i < 43 else i-41
        dispatch, swr, pot = [
            (0xb414, 0x2b70, 0xd454), (0xc5a8, 0x2c38, 0x5d4c),
            (0xc600, 0x2c78, 0x5d94), (0xcc14, 0x2c78, 0x5f20)
        ][group]
        additions[i]=(r["tx"],r["op"],r["input"]+1,dispatch,
                      816 if i<43 else 824,swr,pot,None)
    new = additions.get(i)
    taurus = i in (25, 28, 34, 35)
    ref = {
        "file": n,
        "tx": hex(new[0] if new else [0x3C6, 0x323, 0x33B, 0x3B4, 895, 897][i - 25]),
        "operate": hex(
            new[1] if new else [0x3C0, 0x321, 0x339, 0x3AE, 891, 892][i - 25]
        ),
        "screen": hex(
            new[2] if new else [0x4D5, 0x3F1, 0x411, 0x4BD, 1125, 1129][i - 25]
        ),
        "handler": hex(
            new[3]
            if new
            else [0x10740, 0xD4E4, 0xE13C, 0x10704, 0xE1D0, 0xF6FC][i - 25]
        ),
        "fault": hex(new[4] if new else [0x3F4, 0x344, 0x35C, 0x3E4, 928, 932][i - 25]),
        "enabled_screens": "[18,19]" if i == 37 else "[21,22]" if taurus or i == 36 else "[18,19,20]",
        "queue": "0x1818",
    }
    # SWR pin countdown reload in the state machine just after the drive comparator.
    reload_pc = (
        new[5] if new else 0x3244 if taurus else {29: 0x2F34, 30: 0x2FCC}.get(i, 0x2E20)
    )
    live = {
        "reads": {
            "P0 MAX": [
                hex(
                    new[6]
                    if new
                    else [0x7568, 0x6470, 0x669C, 0x7290, 0x7040, 0x7028][i - 25]
                )
            ]
        }
    }

    return (
        ref,
        reload_pc,
        live,
        new[7] if new else [0x41F, None, 0x37C, 0x40B, 961, 965][i - 25],
    )


def build(i, n, a, b):
    ref, reload_pc, live, mirror = locations(i, n)
    taurus = i in (25, 28, 34, 35)
    reload = int.from_bytes(a[reload_pc : reload_pc + 4], "little")
    assert reload >> 21 == 0x120 and reload & 65535 in (50, 100, 1000)
    mp = guard_map.study(i, n, a, ref)
    h = guard_heat.test(n, a, ref, mp)
    c = guard_cal.calibration(n, a)
    t = cal_trace.trace(n, a, c)
    timer = cal_timer.measure(a, t)
    # Inject the verified P0 MAX load PC. PK5 does not reach this level via POWER.
    drive = cal_drive.sweep(a, t, live)
    two = n.endswith(".pk1")
    lim = [s[1] for s in h["tests"] if s[0] == 2 and s[1]] + [
        next(s[0] for s in h["recovery"] if s[1][1] == 0)
    ]
    # Retain the inspector fields, excluding intermediate sweep traces.
    t["rows"] = [
        {k: row[k] for k in ("ee", "field", "ram", "fallback", "site")}
        for row in t["rows"]
    ]
    return {
        "supply": {
            "file": n,
            "files": [n],
            "two": two,
            "taurus": taurus,
            "codes": []
            if two
            else [r["fallback"] for r in t["rows"] if r["field"].startswith("P1 ")],
            "volts": [30, 35, 48] if two else [32, 38, 48],
            "gain": c["rows"][0]["mul_ram"] / 100,
            "tx": mp["tx"],
            "op": mp["operate"],
            "temperature": mp["temp"],
        },
        "protection": {
            "limits": lim,
            "drive": mp["drive_timer"][0][0],
            "swr": reload & 65535,
            "fault": int(mp["fault"], 16),
        },
        "calibration": {
            "names": [n],
            "t": t,
            "timer_gate": timer["timer_gate"],
            "cold": 120 - min(drive["values"][120]),
            "gate": int(c["edit"]["gate"], 16),
            "marker": None if i >= 38 else 0xB1 if i >= 31 else [0xB1, None, 0xAD, 0xB1, 0xB1, 0xB1][i - 25],
            "mirror": mirror,
        },
    }


if __name__ == "__main__":
    extra = {p.name: p for p in map(Path, sys.argv[1:])}
    out = {}
    dest = Path("evidence/extra-profiles.json")
    previous = json.loads(dest.read_text()) if dest.exists() else {}
    for s in stock_catalog()[25:]:
        n = s["name"]
        if s["id"] in (32, 33):
            continue
        if n not in extra and s.get("stock_only"):
            sha = s["images"][0]["sha"]
            out[sha] = previous[sha]
            continue
        if n not in extra:
            raise ValueError(f"Include {n} to regenerate all profiles")
        out[s["images"][0]["sha"]] = build(s["id"], n, *load(extra[n]))
    Path("evidence/extra-profiles.json").write_text(json.dumps(out, indent=1) + "\n")
