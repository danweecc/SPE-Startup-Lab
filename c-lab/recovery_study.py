"""RF1 recovery and 2K directional-meter sensitivity, simulated watts only."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby
from math import log

from plant import gamma, network
from relay_bank import Contacts, Timing

from contact_replay import decode
from rf_path import Fixture, PathModel


def gate(trim, rail=5, off=-10, drop=0.65):
    # trim fraction measured from the upper end, symmetric gates
    top = 3920 + 5000 * trim
    bottom = 4750 + 5000 * (1 - trim)
    tau = 47e-6 * top * bottom / (top + bottom)  # ms
    vi = (off + drop) * bottom / 9750
    vf = rail * bottom / (top + bottom)
    return tau, vi, vf


def crossing(trim, level, rail=5, off=-10):
    tau, vi, vf = gate(trim, rail, off)
    return tau * log((vf - vi) / (vf - level)) if vi < level < vf else None


def bridges(c, khz, z, p, insert=True, continuous=True):
    # single outgoing wave with a matched source, lossless network
    if not continuous or c.antenna is None:
        return p, p, 0.0, 0.0
    if not insert:
        return p, p * gamma(z) ** 2, 0.0, 0.0
    s = c.bits("SIDE", 2)
    l = c.bits("L", 7) if s else 0
    cap = c.bits("C", 10) if s != 3 else 0
    zin = network(khz, z, l, cap, int(s == 1))
    r1 = p * gamma(zin) ** 2
    rho2 = gamma(z) ** 2
    f2 = max(0, p - r1) / (1 - rho2)
    return p, r1, f2, f2 * rho2


def run(task):
    name, rows = task
    phases = {k: list(g) for k, g in groupby(rows, lambda x: x["phase"])}
    two = name.endswith("pk1")
    out = []
    for delay in (0, 0.5, 1, 2, 4, 5.5, 6, 8, 10):
        m = PathModel(Fixture(decoder=two, recovery_ms=delay))
        for _ in range(20):
            m.step(decode(phases["counter_ptt"][0]), False)
        sh = Contacts(Timing(5, 3, 1))
        for phase in ["counter_ptt", "14060", "7140", "7160"]:
            data = phases[phase]
            edges = {round(float(r["ms"]) * 2): decode(r) for r in data}
            n = len(m.monitor.events)
            peak = [0.0] * 4
            exposure = 0
            for j in range(1, max(edges) + 1):
                if j in edges:
                    row = edges[j]
                t = m.now
                state = m.step(row)
                if two and delay == 0:
                    sh.advance(t)
                    sh.set(t, "insert", bool(row[7] & 768))
                    inserted = sh.actual.get("insert", False)
                    if sh.pending and state["meter"] > 0.1:
                        exposure += 0.5
                    if phase != "counter_ptt" and (m.contacts.pending or sh.pending):
                        meters = bridges(
                            m.contacts, int(phase), 75 - 30j, state["meter"], inserted
                        )
                        peak = [max(x, y) for x, y in zip(peak, meters)]
            if phase == "counter_ptt":
                continue
            ev = m.monitor.events[n:]
            hot = [e["contact"] for e in ev if e["first_overlap"] is not None]
            out.append(
                [
                    name,
                    phase,
                    delay,
                    len(ev),
                    len(hot),
                    " ".join(sorted(set(hot))),
                    *(
                        [exposure, *[round(x, 3) for x in peak]]
                        if two and delay == 0
                        else [""] * 5
                    ),
                ]
            )
    return out


if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        tasks = [
            (n, list(g)) for n, g in groupby(csv.DictReader(f), lambda x: x["build"])
        ]
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build phase delay_ms commands overlap groups shunt_live_ms F1_peak R1_peak F2_peak R2_peak".split()
        )
        for batch in pool.map(run, tasks):
            w.writerows(batch)
            f.flush()
