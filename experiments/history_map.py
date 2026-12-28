"""Execute stock CPU1 calibration and protection slices by exact package."""

import csv
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cal_drive
import cal_trace
import guard_cal
import guard_map
from calibration import profiles
from core_matrix import jobs
from derive_extra import locations
from flash import digest
from hardware_cycles import write


def compare(job):
    i, n, a, _b = job
    k = {32: 12, 33: 13}.get(i, i)
    if k < 25:
        ref = next(
            x
            for x in csv.DictReader(Path("evidence/guard-swr.csv").read_text().splitlines())
            if x["path"] == "pin" and int(x["build"]) == k
        )
        ref["file"] = n
        live = list(map(json.loads, Path("evidence/cal-live.jsonl").read_text().splitlines()))[k]
    else:
        ref, _, live, _ = locations(k, n)
    m = guard_map.study(k, n, a, ref)
    t = cal_trace.trace(n, a, guard_cal.calibration(n, a))
    checked = profiles()[digest(a)]["t"]
    assert all(
        [(x[field]) for x in t["rows"]] == [x[field] for x in checked["rows"]]
        for field in ("field", "ee", "ram", "fallback")
    )
    temp = cal_drive.sweep(a, t, live)
    vals = temp["values"][120]
    row = {
        "id": i,
        "file": n,
        "arm": m["drive_timer"][0][0],
        "gap": m["drive_timer"][0][1],
        "alternate_arm": m["drive_timer"][1][0],
        "alternate_gap": m["drive_timer"][1][1],
        "fault": m["fault"],
        "drive": m["drive"],
        "thermal_trip": m["thermal_trip"],
        "max_pc": temp["entry"],
        "spi": temp["store"],
        "cold": 120 - min(vals),
        "steps": " ".join(
            f"{j}={v}" for j, v in enumerate(vals) if not j or vals[j - 1] != v
        ),
        "selector_ram": hex(t["selector"]) if t["selector"] else "",
        "inputs_for_245": "1-255"
        if t["selector_runs"].get(245) == list(range(1, 256))
        else " ".join(map(str, t["selector_runs"].get(245, []))),
        "p1_variants": " ".join(map(str, t["selector_runs"])),
    }
    return row, [
        {
            "id": i,
            "file": n,
            "field": x["field"],
            "ee": hex(x["ee"]),
            "ram": hex(x["ram"]),
            "fallback": x["fallback"],
            "site": hex(x["site"]),
            "variant": x.get("alt", ""),
        }
        for x in t["rows"]
    ]


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        allrows = list(pool.map(compare, jobs(Path(sys.argv[1]))))
    write(Path("evidence/history-guards.csv"), [x for x, _ in allrows])
    write(Path("evidence/history-fields.csv"), [field for _, rows in allrows for field in rows])
