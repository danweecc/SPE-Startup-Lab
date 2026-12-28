"""Read CPU2's PTT state and countdown after a short release."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from unicorn.mips_const import UC_MIPS_REG_GP

from fw import dis
from rekey import jobs, keyed


def run(job):
    d = dis(job[3])
    (k,) = [
        k
        for k, v in d.items()
        if v.startswith("lui $a0, 0x4000")
        and d[k - 4].startswith("jal ")
        and d[k + 8].endswith(", 0xa")
    ]
    r = keyed(job)
    p = r.p
    out = []
    with r.cores(False):
        r.advance(r.time + 500)
        gp = p.u.reg_read(UC_MIPS_REG_GP) & 65535

        def addr(j):
            assert d[j].startswith("sb ") and d[j].endswith("($gp)")
            return gp + int(d[j].split(", ")[1].split("(")[0], 0)

        state, timer = (
            addr(k + 32),
            addr(k + 16 if d[k + 16].startswith("sb ") else k + 20),
        )
        assert (
            d[k + 36].startswith("lbu ")
            and d[k + 44].endswith(", -1")
            and d[k + 40].endswith(", 0xff")
        )
        r.delta = 360
        r.setptt(0)
        mark = r.n
        for t in range(0, 13001, 10):
            if t:
                r.step()
            if t == 500:
                r.setptt(1)
            msg = ""
            if mark != r.n:
                mark = r.n
                w = r.trace[-1][3]
                if w >> 26 == 16:
                    msg = str(w & 3)
            if t % 500 == 0 or msg:
                out.append(
                    [
                        job[1],
                        hex(k - 4),
                        hex(state),
                        hex(timer),
                        t,
                        r.ptt,
                        p.u.mem_read(state, 1)[0],
                        p.u.mem_read(timer, 1)[0],
                        msg,
                    ]
                )
    return out


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(8) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build release_call state_addr timer_addr us PTT state timer tag16".split()
        )
        for rows in pool.map(run, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()
