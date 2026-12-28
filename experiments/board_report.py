"""Reduce board_survey traces to firmware-free hardware evidence."""

import csv
import json
import sys
from pathlib import Path

from board_profiles import MODELS, WORDS
from flash import catalog

out = Path(__file__).resolve().parent.parent / "hardware"
rows = list(map(json.loads, Path(sys.argv[1]).read_text().splitlines()))
io = list(map(json.loads, (out / "io.jsonl").read_text().splitlines()))
assert (
    [x["name"] for x in rows]
    == [x["name"] for x in catalog()]
    == [x["name"] for x in io]
)


def write(file, data):
    with (out / file).open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)


boards = []
gpio = []
events = []
for x, raw in zip(rows, io):
    name = x["name"]
    small = not name.endswith(".pk1")
    snap = {a["stage"]: a for a in x["snap"]}

    def oc(stage, snap=snap):
        return snap[stage]["oc"][1]

    def seq(stage, x=x):
        return " ".join(
            f"{w:04X}" for s, t, d, w in x["edges"] if s == stage and d == 34
        )

    for stage, a in snap.items():
        events.append(
            {
                "build": name,
                "step": stage,
                "ms": a["time"],
                "out20": f"{a['words'][0]:04X}",
                "out21": f"{a['words'][1]:04X}",
                "out22": f"{a['words'][2]:04X}",
                "changes22": seq(stage),
                "oc1": a["oc"][0],
                "oc2": a["oc"][1],
                "lcd_bottom": a["lcd"].strip(),
                "lcd_top": a["top"].strip(),
            }
        )
    link = ""
    if small:
        assert [snap[k]["lcd"].split("~")[2].strip() for k in ("antA", "antB")] == [
            "2",
            "1",
        ], name
        assert x["ctrl"][:2] == [0x800E] * 2 and oc("hotM") > oc("cool")
        assert all(w & ~0x83FF == 0 for _, _, d, w in x["edges"] if d == 34)
        assert not any(w & 0x1000 for _, _, d, w in x["edges"] if d == 33)
        assert x["atu"] > 10 and set(x["bands"]) <= {128, 0}
        assert {a["words"][2] for k, a in snap.items() if k.startswith("band")} == set(
            WORDS
        )
        assert len(x["setters"]) == 2 and all(s["calls"] for s in x["setters"])
        if len(x["tach"]) == 4:
            refs = [v.split(", ")[1] for _, v in x["tach"]]
            stores = [s["delay"][0] for s in x["setters"]]
            assert refs[0] != refs[2] and all(
                stores[i // 2].startswith("sh ") and stores[i // 2].endswith(v)
                for i, v in enumerate(refs)
            )
            link = " ".join(refs[::2])
    else:
        assert x["ctrl"][1] == 0 and not x["pwm"]
    boards.append(
        {
            "model": MODELS[name[-3:]],
            "build": name,
            "PR3": x["ctrl"][2],
            "OC2_store": f"{x['setters'][1]['store']:X}" if small else "",
            "OC2_calls": " ".join(f"{v:X}" for v in x["setters"][1]["calls"])
            if small
            else "",
            "IC12_IC34": link,
            "cool": oc("cool"),
            "hotM": oc("hotM"),
            "coolM": oc("coolM"),
            "hotP0": oc("hotP0"),
            "hotP8": oc("hotP8"),
            "band30to20": seq("band1"),
            "ant": seq("antA"),
            "ptt": seq("ptt"),
            "trip": seq("fault"),
            "atu_samples": x["atu"],
            "atu22": " ".join(f"{w:04X}" for w in x["bands"]),
        }
    )
    for i, cpu in enumerate("MP"):
        for port, mask in enumerate(raw[cpu]["out"]):
            for bit in range(16):
                flag = 1 << bit
                if not mask & flag:
                    continue
                hi, lo = [
                    [
                        s
                        for s, a in snap.items()
                        if s not in ("boot", "settle") and a["pins"][i][j][port] & flag
                    ]
                    for j in (0, 1)
                ]
                status = (
                    "both levels"
                    if hi and lo
                    else "high only"
                    if hi
                    else "low only"
                    if lo
                    else "no later writes"
                )
                gpio.append(
                    {
                        "build": name,
                        "cpu": i + 1,
                        "pad": "R" + chr(65 + port) + str(bit),
                        "post_boot": status,
                        "high": " ".join(hi),
                        "low": " ".join(lo),
                    }
                )
write("board-builds.csv", boards)
write("board-events.csv", events)
write("gpio-activity.csv", gpio)
print(
    len(rows),
    len(events),
    len(gpio),
    sum(bool(b["IC12_IC34"]) for b in boards),
    "tach links",
)
