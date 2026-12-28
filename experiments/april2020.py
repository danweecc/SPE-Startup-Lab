"""Read-only private package comparison, stimulus applied to disposable RAM only."""

import csv
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

from cal_drive import sweep
from calibration import profiles
from core_matrix import jobs
from flash import digest
from rx28 import configured


def run(root):
    pair = {j[0]: j for j in jobs(root) if j[0] in (29, 31)}
    report = {}
    for side in (2, 3):
        a, e = (pair[i][side] for i in (31, 29))
        strings = lambda b: set(re.findall(rb"[ -~]{6,}", b))
        report[f"CPU{side - 1}"] = {
            "bytes_each": len(a),
            "changed_offsets": sum(x != y for x, y in zip(a, e, strict=True)),
            "changed_pages": [
                i // 4096
                for i in range(0, len(a), 4096)
                if a[i : i + 4096] != e[i : i + 4096]
            ],
            "unique_printable_runs": [
                len(strings(x) - strings(y)) for x, y in ((a, e), (e, a))
            ],
        }
    maps = [profiles()[digest(pair[i][2])]["t"] for i in (31, 29)]
    from hardware_cycles import write
    from search_builds import replay

    write(Path("evidence/april-atu.csv"), [replay(pair[i]) for i in (29, 31)])
    fields = []
    for a, e in zip(*(m["rows"] for m in maps), strict=True):
        assert all(a[k] == e[k] for k in ("field", "ee", "ram"))
        fields.append(
            [
                a["field"],
                hex(a["ee"]),
                hex(a["ram"]),
                a["fallback"],
                e["fallback"],
                hex(a["site"]),
                hex(e["site"]),
            ]
        )
    report["changed_fallbacks"] = dict(
        Counter(x[0].rsplit(" ", 1)[0] for x in fields if x[3] != x[4])
    )
    report["boots"] = []
    for i, m, pc in zip((31, 29), maps, (0x7064, 0x7040), strict=True):
        job = pair[i]
        from guard_map import study

        guard = study(
            i,
            job[1],
            job[2],
            {
                "file": job[1],
                "tx": "0x37f",
                "operate": "0x37b",
                "fault": "0x3a0",
                "handler": hex(0xE354 if i == 31 else 0xE1D0),
                "queue": "0x1818",
                "screen": hex(1125),
                "enabled_screens": "[18,19,20]",
            },
        )
        report[job[1] + " protection"] = {
            k: guard[k]
            for k in ("labels", "drive_timer", "thermal_trip", "thermal_cmp")
        }
        d = sweep(job[2], m, {"reads": {"P0 MAX": [hex(pc)]}})
        report[job[1]] = {k: d[k] for k in ("entry", "end", "writer", "store")}
        report[job[1]]["steps_at_120"] = [
            [j, v]
            for j, v in enumerate(d["values"][120])
            if not j or d["values"][120][j - 1] != v
        ]
        for series in (15, 25):
            for programmed in (False, True):
                r = configured(job, True, True, identity=series)
                e = r.m.ee
                if programmed:
                    for x in m["rows"][:66]:
                        e[x["ee"]] = 100 + x["ee"] % 11
                before = bytes(e)
                r.advance(2700)
                lines = r.m.screen()
                reads = [x for x in m["rows"] if x["field"].startswith(("P0 ", "RF "))]
                differences = [
                    x["field"]
                    for x in reads
                    if (r.m.c.get(x["ram"]) & 255)
                    != (before[x["ee"]] if programmed else x["fallback"])
                ]
                report["boots"].append(
                    {
                        "file": job[1],
                        "identity": series,
                        "seed": "valid" if programmed else "erased",
                        "standby": any("Standby" in x for x in lines),
                        "changes": len(r.m.changes),
                        "cal_writes": sum(
                            0x805F <= int(x[1], 16) <= 0x80A0 for x in r.m.changes
                        ),
                        "changed_addresses": [
                            hex(k) for k in range(len(e)) if before[k] != e[k]
                        ],
                        "cal_ram_differences": differences,
                    }
                )
    with open("evidence/april-calibration.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            ["field", "EEPROM", "RAM", "A_fallback", "E_fallback", "A_PC", "E_PC"]
        )
        w.writerows(fields)
    Path("evidence/april-comparison.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    run(Path(sys.argv[1]))
