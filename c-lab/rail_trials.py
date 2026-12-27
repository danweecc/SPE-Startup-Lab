"""Run compiled replacement pair with host-only supply fixtures."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from route_compare import Unified, VirtualPA, catalog, new_workspace, uart


def run(args):
    i, case = args
    with TemporaryDirectory() as td:
        p = Path(td) / "virtual.db"
        new_workspace(p, i)
        r = Unified(p, True)
        name = catalog()[i]["name"]
        r.frequency(7100)
        r.advance(150)
        r.pa = pa = VirtualPA(name, 8, 0.5, 25, supervised=True)
        pa.bridge = True
        rows = []

        def take(stage, ms):
            r.advance(ms)
            out = pa.output
            rows.append(
                [
                    name,
                    case,
                    stage,
                    ms,
                    r.mode,
                    r.get(118),
                    out["target_v"],
                    out["rail"],
                    out["watts"],
                    out["heat"],
                    out["efficiency_pct"],
                    out["supervision"],
                    out["rail_fault"],
                    r.m.report()["fault"],
                    r.p.report()["fault"],
                    r.m.report()["permit"],
                    r.p.report()["permit"],
                ]
            )

        take("idle", 60)
        if case == "timeout":
            pa.override_v = 0
        uart(r, 13)
        take("rise", 40)
        if case == "timeout":
            take("no_start", 2250)
            return rows
        take("ready", 280)
        if case == "stale":
            pa.freeze_samples = True
            take("freeze", 40)
        elif case == "high":
            pa.override_v = 57
            take("overvoltage", 10)
        elif case == "stuck":
            pa.override_v = pa.rail
            uart(r, 13)
            take("stuck_on", 4150)
        elif case == "settle":
            pa.override_v = pa.rail
            uart(r, 11)
            take("no_change", 1250)
        elif case == "drain":
            uart(r, 13)
            take("decay", 100)
            uart(r, 13)
            take("early_retry", 400)
            take("residual", 500)
            take("below_3", 600)
            take("off", 2100)
            uart(r, 13)
            take("restart", 350)
        else:
            uart(r, 11)
            take("changing", 40)
            take("settled", 700)
            r.p.port[5] = 0
            take("tx", 240)
            pa.override_v = 10
            take("sag", 5)
            take("brownout", 20)
            pa.override_v = None
            take("latched", 30)
        return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(7) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build case stage dwell_ms mode level target rail watts heat efficiency state cause CPU1 CPU2 permit1 permit2".split()
        )
        jobs = [(i, "normal") for i in range(len(catalog()))] + [
            (i, c)
            for i in (4, 7, 8, 6, 25)
            for c in ("stale", "high", "stuck", "timeout", "settle")
        ]
        jobs.extend((i, "drain") for i in range(len(catalog())))
        for a in pool.map(run, jobs):
            w.writerows(a)
            f.flush()
