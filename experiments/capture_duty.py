"""Virtual IC5 edge triplets and static RD12 levels."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from checkpoint import Checkpoint
from core_matrix import jobs
from fw import dis
from lab import IO
from rx28 import configured


def run(job):
    r = configured(job, cat=True, tuner=True)
    p, m = r.p, r.m
    with r.cores(False):
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        r.advance(3000)
    base = Checkpoint(r)
    z = dis(job[3])
    gp = 65536 + int(z[0x102C].split()[-1], 0)
    starts = [
        k
        for k, v in z.items()
        if 0x1800 < k < 0x2100 and v.startswith("lw ") and "0x810(" in v
    ]
    count = None
    if starts:
        s = z[starts[0] + 4]
        assert s.startswith("lhu ") and "($gp)" in s, (job[1], s)
        count = gp + int(s.split(", ")[1].split("(")[0], 0)
    rows = []
    for duty in (0, 25, 75, 100):
        base.restore()
        before = p.irqs[21]
        with r.cores(False):
            for j in range(140):
                if duty in (25, 75):
                    for k, t in enumerate((100, 100 + 10 * duty, 1100)):
                        p.port[3] = (p.port.get(3, 0) & ~4096) | (4096 if k != 1 else 0)
                        p.c.put(IO + 0x810, t)
                        p.flag(0x81030, 1 << 21)
                        r.step()
                else:
                    p.port[3] = (p.port.get(3, 0) & ~4096) | (4096 if duty else 0)
                r.advance(r.time + 8)
        tags = [v & 65535 for _, t, _, v, *_ in r.trace if v >> 26 == 4 and t > 3000]
        rows.append(
            [
                job[1],
                duty,
                p.irqs[21] - before,
                hex(p.c.get(IO + 0x2800)),
                int(bool(m.c.get(IO + 0x81060) & 512)),
                len(tags),
                " ".join(map(str, sorted(set(tags)))),
                tags.count(duty * 100),
                hex(count) if count else "",
                int.from_bytes(p.u.mem_read(count, 2), "little") if count else "",
            ]
        )
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build duty serviced IC5CON CPU1_IC2_enabled reports values matches peer_count_address final_count".split()
        )
        for rows in pool.map(run, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()
