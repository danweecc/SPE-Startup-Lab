"""Read-only 10 us follow-up. Use the identical counter fixture."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from unicorn.mips_const import UC_MIPS_REG_GP

from switch_audit import capture, jobs


def run(job, variant=None):
    i, n, a, _ = job
    # Conditional mode-2 test is present only in the seven four-call applications.
    offset = int.from_bytes(a[0x2BE8:0x2BEA], "little", signed=True)
    tracked = i in (2, 17, 18, 19, 28, 34, 35)
    gp = None

    def sample(r):
        nonlocal gp
        m, p = r.m, r.p
        if gp is None:
            gp = m.u.reg_read(UC_MIPS_REG_GP) & 65535
        loc = gp + offset
        mode = (m.c.get(loc & ~3) >> (8 * (loc % 4))) & 255 if tracked else ""
        return (
            p.lines.get(5, 0) & 1,
            m.lines.get(0, 0) >> 7 & 1,
            m.lines.get(6, 0) & 3,
            m.pots[0],
            m.lines.get(3, 0) >> 7 & 1,
            p.lines.get(1, 0) >> 14 & 3,
            mode,
        )

    return capture(job, zoom=True, observer=sample, variant=variant)


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(7) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build group phase us RF1 KIN KOUT x20 x21 x22 ptt RF0 RA7 alc P0 RD7 inhibit mode".split()
        )
        for rows in pool.map(run, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()
