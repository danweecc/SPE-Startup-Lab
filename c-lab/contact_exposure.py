"""RF incident on an assumed path just before/after each virtual contact edge."""

import csv
import sys
from itertools import groupby
from math import exp
from pathlib import Path

from alc_micro import onset


def replay(data, case):
    # Integer microseconds, with contact transitions and bounce as separate events.
    old = data[0]
    t0 = int(old["us"])
    events = []
    for i, r in enumerate(data):
        t = int(r["us"]) - t0
        events.append((t, 0, i, "pin", 0))
        for col, label, mask in [
            ("KIN", "KIN", 1),
            ("KOUT", "KOUT", 1),
            ("x20", "C", 1023),
            ("x21", "L", 127),
        ]:
            change = (int(old[col]) ^ int(r[col])) & mask
            while change:
                bit = change & -change
                change -= bit
                value = int(bool(int(r[col]) & bit))
                delay = (
                    (5000 if value else 3000)
                    if case != "slow transfer" or label not in ("KIN", "KOUT")
                    else 12000
                )
                name = (
                    label
                    if label in ("KIN", "KOUT")
                    else label + str(bit.bit_length() - 1)
                )
                for j, dt in enumerate((0, 500, 1000)):
                    events.append((t + delay + dt, j + 1, i, name, value ^ (j == 1)))
        old = r
    a = data[0]
    actual = {k: int(a[k]) for k in ("KIN", "KOUT")}
    previous = 0
    rail = 1
    released = None
    tail = 0

    def target():
        return int(a["RF0"]) == int(a["build"].endswith("pk1"))

    def allowed():
        return (
            a["RF1"] == "0"
            and (case != "RA7 gate" or a["RA7"] == "1")
            and (case != "RF0 gate" or target())
        )

    def path(t):
        drive = 0 if case == "quiet" else 8
        on = released is not None and t - released >= 430
        gain = 50 * rail**2 if on else (0.01 if case == "leakage" else 0)
        pa = max(tail, drive * actual["KIN"] * gain)
        bypass = drive * (1 - actual["KIN"])
        return (
            drive,
            pa,
            bypass,
            pa * 0.97 * actual["KOUT"] + bypass * (1 - actual["KOUT"]),
        )

    if allowed():
        released = -100000
    for t, j, i, k, v in sorted(events):
        dt = t - previous
        previous = t
        # C-only storage scenario. Pout=400*(V/50.3)^2 at 60% efficiency.
        # Divide stored energy loss between a nominal bleeder and driven PA.
        if case.startswith("storage") and not target():
            cap = float(case.split()[1]) / 1000
            live = (
                0
                if released is None or not actual["KIN"]
                else max(0, min(dt, t - released - 430))
            )
            rail *= exp(-dt / 1e6 - (live / 1e6) * 400 / (0.6 * cap * 50.3**2))
        else:
            rail = float(target()) + (rail - float(target())) * exp(
                -dt
                / (
                    60000
                    if target()
                    else 30000
                    if case == "fast discharge"
                    else 1000000
                )
            )
        tail *= exp(-dt / 1500) if case == "tail" else 0
        before = path(t)
        if k == "pin":
            a = data[i]
            if not allowed():
                released = None
            elif released is None:
                released = t
            if case == "tail":
                tail = before[1]
            continue
        # A rapid reversal invalidates earlier scheduled edges.
        if k in ("KIN", "KOUT"):
            if a[k] != data[i][k]:
                continue
            actual[k] = v
        if case == "tail":
            tail = before[1]
        after = path(t)
        if k == "KIN":
            w = before[0]
        elif k == "KOUT":
            w = max(before[2], after[2], before[1] * 0.97, after[1] * 0.97)
        else:
            w = max(before[3], after[3])
        yield k, j, t, w, a


def report(d):
    with (d / "order.csv").open() as f:
        affected = {
            r["build"]: r["status"]
            for r in csv.DictReader(f)
            if r["case"] == "adjacent" and r["status"].startswith("low")
        }
    with (d / "exposure-pins.csv").open() as f:
        for n, g in groupby(csv.DictReader(f), lambda x: x["build"]):
            data = [r for r in g if r["phase"] == "adjacent"]
            if n not in affected:
                continue
            for case in [
                "base",
                "quiet",
                "RA7 gate",
                "RF0 gate",
                "fast discharge",
                "slow transfer",
                "tail",
                "leakage",
                "storage 1",
                "storage 5",
                "storage 10",
                "storage 20",
                "storage 50",
            ]:
                summary = {}
                for k, j, t, w, r in replay(data, case):
                    key = k if k in ("KIN", "KOUT") else k[0]
                    s = summary.setdefault(key, [t, 0, 0, 0, set()])
                    s[1] += 1
                    s[2] += int(w > 0.1)
                    s[3] = max(s[3], w)
                    s[4].add(k)
                for k, (t, count, hits, peak, lines) in summary.items():
                    yield [
                        n,
                        affected[n],
                        case,
                        k,
                        t + 10,
                        count,
                        hits,
                        round(peak, 6),
                        " ".join(sorted(lines)),
                        round(onset(int(data[0]["P0"])), 2),
                    ]


if __name__ == "__main__":
    with open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build order scenario group first_edge_us edges above_point_one_W peak_W contacts illustrative_ALC_onset_W".split()
        )
        w.writerows(report(Path(__file__).resolve().parents[1] / "hardware/rf-study"))
