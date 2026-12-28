"""Replay cold starts from synthetic erased EEPROM, grouped by model."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from calibration import profiles
from core_matrix import jobs
from flash import digest
from hardware_cycles import FAMILIES, seed
from lab import Rig


def boot(j):
    i, n, a, b = j
    group = {"1": "2K", "2": "1.3K", "3": "1.5K", "4": "1.5K Taurus", "5": "1K Taurus"}[
        n[-1]
    ]
    t = profiles()[digest(a)]["t"]
    fields = [x for x in t["rows"] if x["field"].split()[0] in ("P0", "RF", "P1")]
    out = []
    for fmt, codes in enumerate(FAMILIES[group][1]):
        for series, code in enumerate(codes, 1):
            inp = seed(group, code)
            r = Rig((a, b), inp)
            r.advance(2100)
            m = r.m

            def status(m=m):
                lcd = " ".join(m.screen())
                return next(
                    (s for s in ("Wrong Firmware", "Standby") if s in lcd), "Other"
                )

            if status() == "Other":
                r.advance(11600)
            ok = status() == "Standby"

            def read(k, m=m):
                return m.c.get(k) & 255

            sel = t["selector"]
            vals = [read(f["ram"]) for f in fields] if ok else []
            changes = [f["field"] for f, x in zip(fields, vals) if x != f["fallback"]]
            mapped = {f["ee"] for f in fields}
            writes = [x for x in m.changes if int(x[1], 16) in mapped]
            out.append(
                [
                    i,
                    n,
                    group,
                    series,
                    fmt,
                    code,
                    status(),
                    m.ee[179 if group == "2K" else 156],
                    read(sel) if sel and ok else "",
                    len(writes),
                    " ".join(
                        f"{addr}={old:02x}>{new:02x}" for _, addr, old, new in writes
                    ),
                    "|".join(changes),
                    bytes(vals).hex(),
                ]
            )
    return out


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "id",
                "file",
                "model",
                "series",
                "format",
                "identity",
                "status",
                "after",
                "selector",
                "mapped_writes",
                "stores",
                "vs_fallback",
                "ram_hex",
            ]
        )
        for rows in pool.map(boot, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()
