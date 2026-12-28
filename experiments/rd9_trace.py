"""Change the CPU1 tachometer stimulus independently of CPU2 capture channels."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from checkpoint import Checkpoint
from core_matrix import jobs
from fw import dis
from rx28 import configured


def run(job):
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    z = dis(job[2])
    direct = " ".join(
        f"{k:X}"
        for k, v in z.items()
        if v.startswith("lw ")
        and "0x60d0(" in v
        and ("0x200" in z.get(k + 4, "") or ", 9," in z.get(k + 4, ""))
    )
    with r.cores(False):
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        r.advance(3000)
        r.press(13)
        r.advance(3850)
        if "--tx" in sys.argv:
            r.setptt(1)
            m.adc[:5] = [180, 8, 180, 8, 100]
            r.advance(4300)
    snap = Checkpoint(r)
    out = []
    for state in ["idle", "edges", "stall", "low"]:
        snap.restore()
        start = m.irqs[9]
        r.board.fan5 = state in ("edges", "stall")
        if state == "low":
            r.board.faults.add("RD9 low")
        with r.cores(False):
            warning = ""
            for j in range(55):
                if j == 12 and state == "stall":
                    r.board.fan5_stall = True
                r.advance(r.time + 100)
                text = " ".join(" ".join(m.screen()).replace("~", " ").split())
                if "WARNING" in text or "ALARM" in text:
                    warning = text[:92]
            out.append(
                [
                    job[1],
                    state,
                    direct,
                    m.irqs[9] - start,
                    r.board.pulses,
                    round(r.board.fan5_rpm),
                    m.lines.get(5, 0) >> 1 & 1,
                    warning,
                ]
            )
    return out


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build state direct_tests IC2 edges rpm RF1 warning".split())
        for rows in pool.map(run, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()
