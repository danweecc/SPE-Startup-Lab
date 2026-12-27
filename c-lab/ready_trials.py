"""Early PTT, explicit re-key, supply dip and hardware inhibit in the replacement pair."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from rail_trials import Unified, VirtualPA, catalog, new_workspace, uart


def trial(i):
    with TemporaryDirectory() as td:
        p = Path(td) / "bench.db"
        new_workspace(p, i)
        r = Unified(p, True)
        n = catalog()[i]["name"]
        r.frequency(7100)
        r.advance(150)
        r.pa = pa = VirtualPA(n, 8, 0.5, 25, supervised=True)
        pa.bridge = True
        r.advance(60)
        rows = []

        def check(label, ms):
            peak = 0
            seen = False
            for _ in range(ms * 2):
                r.step()
                out = pa.output
                seen |= (
                    out["bias_request"]
                    or out["gate_command"]
                    or out["bias"]
                    or r.mode == "TX"
                )
                peak = max(peak, out["watts"])
            rows.append(
                [
                    n,
                    label,
                    ms,
                    r.mode,
                    out["supervision"],
                    int(seen),
                    peak,
                    out["watts"],
                    int(out["analog_inhibit"]),
                    r.get(1004),
                    r.m.report()["permit"],
                    r.p.report()["permit"],
                ]
            )

        for key, label, ms in [(13, "start", 350), (11, "change", 850)]:
            uart(r, key)
            r.p.port[5] = 0
            check(label, ms)
            r.p.port[5] = 4096
            r.advance(50)
            r.p.port[5] = 0
            check(label + "_retry", 80)
            if key == 13:
                r.p.port[5] = 4096
                r.advance(70)
        prior = pa.rail
        pa.override_v = 10
        check("dip", 5)
        pa.rail = prior
        pa.override_v = None
        r.advance(350)
        check("held", 50)
        r.p.port[5] = 4096
        r.advance(70)
        r.p.port[5] = 0
        check("retry", 80)
        pa.drive = 95
        check("drive", 4)
        return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(7) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build case duration mode state any_request peak end_W comparator qualified permit1 permit2".split()
        )
        for a in pool.map(trial, range(len(catalog()))):
            w.writerows(a)
            f.flush()
