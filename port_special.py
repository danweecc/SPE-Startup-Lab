"""Exercise late protection recovery, the alternate fan path and 2K type 04."""

import csv
import os
import sys
from pathlib import Path

from core_matrix import jobs
from port_sweep import Observer
from rx28 import configured


def run(job):
    i, n, b, pb = job
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    obs = [Observer(m, b), Observer(p, pb)]
    rows = []
    supply = []

    def flush(tag):
        for cpu, o in zip(("M", "P"), obs):
            for k, v in o.flush().items():
                rows.append([n, cpu, tag, *k, v])

    with r.cores(False):
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        r.advance(3000)
        if n.endswith("pk1"):
            r.press(13)
            r.advance(3900)
            r.setptt(1)
            m.adc[:5] = [180, 8, 180, 8, 100]
            r.advance(4500)
            r.press(12)
            r.advance(r.time + 600)
            r.press(12)
            r.advance(r.time + 600)
            for raw in (0, 93, 186):
                p.adc[5] = raw
                start = r.time
                r.advance(start + 950)
                tags = {
                    v & 65535
                    for _, t, _, v, *_ in r.trace
                    if v >> 26 == 4 and t > start + 500
                }
                supply.append(
                    [
                        n,
                        raw,
                        " ".join(map(str, sorted(tags))),
                        " ".join(" ".join(m.screen()).replace("~", " ").split()),
                    ]
                )
            return rows, supply
        r.press(13)
        r.advance(3900)
        flush("setup_special")
        if n in ("14_10_15_A_15s.pk2", "31_07_18_C_15s.pk2"):
            m.adc[:5] = [180, 160, 180, 8, 100]
            r.setptt(1)
            r.advance(r.time + 450)
            r.board.faults.add("SWR trip")
            r.advance(r.time + 300)
            flush("qualified")
            r.board.faults.clear()
            r.advance(r.time + 700)
            flush("qualified_clear")
            m.adc[1] = 8
            r.board.faults.add("RD9 low")
            r.advance(r.time + 1300)
            flush("rd9_late")
            r.board.faults.clear()
            r.advance(r.time + 700)
            flush("rd9_late_clear")
        else:
            word = next(a for _, _, a, *_ in reversed(r.trace) if a >> 26 == 35)
            p.spi.clear()
            p.spi.append((word & ~0xF000) | 0xE000)
            p.flag(0x81040, 128)
            r.advance(r.time + 1600)
            flush("synthetic23E")
    return rows, supply


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    d = Path(sys.argv[2])
    with (
        open(d / "special-events.csv", "w", newline="") as f,
        open(d / "rail04.csv", "w", newline="") as g,
    ):
        w, v = [csv.writer(h, lineterminator="\n") for h in (f, g)]
        w.writerow("build cpu phase bank offset bytes pc ra reads".split())
        v.writerow("build AN5 tag04 display".split())
        for j in jobs(Path(sys.argv[1])):
            if j[1] in (
                "14_10_15_A_15s.pk2",
                "31_07_18_C_15s.pk2",
                "08_06_26_A_V3.pk3",
                "15_04_26_A_V3.pk2",
                "08_06_26_A_V3.pk2",
                "08_06_26_A_T.pk4",
                "08_06_26_A_T.pk5",
            ) or j[1].endswith("pk1"):
                a, b = run(j)
                w.writerows(a)
                v.writerows(b)
                f.flush()
                g.flush()
