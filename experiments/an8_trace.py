"""Differential ADC and DISPLAY sweep on an isolated stock pair."""

import csv
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from unicorn import UC_HOOK_CODE

from checkpoint import Checkpoint
from core_matrix import jobs
from fw import dis
from rx28 import configured


def run(job):
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    reads = set()

    def hook(u, pc, size, x):
        reads.add((x, pc & 0xFFFFFF))

    with r.cores(False):
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        r.advance(3000)
        r.press(13)
        r.advance(3850)
        r.setptt(1)
        m.adc[:5] = [180, 8, 180, 8, 100]
        r.advance(4300)
    snap = Checkpoint(r)
    z = dis(job[2])
    gp = 65536 + int(z[0x102C].split()[-1], 0)
    refs = {}
    for k, s in z.items():
        v = re.search(r", (-?0x[\da-f]+)\(\$gp\)", s)
        if v:
            refs.setdefault(gp + int(v[1], 0), []).append((k, s.split()[0]))

    def words():
        b = m.u.mem_read(0, 8192)
        return [int.from_bytes(b[i : i + 2], "little") for i in range(0, len(b), 2)]

    def lcd():
        return " ".join(" ".join(m.screen()).replace("~", " ").split())

    data = []
    for v in (0, 73, 180, 320):
        snap.restore()
        m.adc[8] = v
        with r.cores(False):
            r.advance(5000)
        data.append(words())
    rows = []
    for j, values in enumerate(zip(*data)):
        if len(set(values)) < 3:
            continue
        a = j * 2
        linear = values[1:] == (235, 580, 1032)
        kind = (
            "linear"
            if linear
            else "sample"
            if values[1:] == (73, 180, 320)
            else "derived"
        )
        if kind != "sample" and any(s == "sh" for k, s in refs.get(a, ())):
            for k, s in refs[a]:
                if s.startswith("l"):
                    m.u.hook_add(
                        UC_HOOK_CODE, hook, a, begin=0x9D000000 + k, end=0x9D000000 + k
                    )
        rows.append(
            [
                job[1],
                hex(a),
                kind,
                *values,
                " ".join(f"{s}@{k:X}" for k, s in refs.get(a, ())),
            ]
        )

    screens = []
    for v, drive in [(0, 100), (73, 100), (180, 100), (320, 100), (180, 200), (180, 0)]:
        snap.restore()
        m.adc[8] = v
        m.adc[4] = drive
        with r.cores(False):
            r.advance(5200)
            base = m.screen()[1].strip()
            r.press(12)
            r.advance(r.time + 850)
            screens.append(
                [
                    job[1],
                    v,
                    drive,
                    base,
                    lcd(),
                    m.pots[0],
                    m.lines.get(6, 0) & 3,
                    m.lines.get(5, 0) & 2,
                ]
            )
    for row in rows:
        row.append(
            " ".join(f"{pc:X}" for x, pc in sorted(reads) if x == int(row[1], 16))
        )
    return rows, screens


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with (
        ProcessPoolExecutor(5) as pool,
        open(sys.argv[2], "w", newline="") as f,
        open(sys.argv[3], "w", newline="") as g,
    ):
        a, b = [csv.writer(h, lineterminator="\n") for h in (f, g)]
        a.writerow(
            "build address kind at0 at73 at180 at320 GP_references observed_reads".split()
        )
        b.writerow("build AN8 AN4 normal DISPLAY P0 RG01 RF1_mask".split())
        for rows, panels in pool.map(run, jobs(Path(sys.argv[1]))):
            a.writerows(rows)
            b.writerows(panels)
            f.flush()
            g.flush()
