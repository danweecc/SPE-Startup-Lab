"""Use a distinctive virtual 40 m calibration triplet to distinguish literals from table reads."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from fw import dis
from p0_override import S, configured, jobs


def setup(job):
    n = job[1]
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    m.adc[5] = p.adc[0] = p.adc[8] = 75
    p.adc[1] = 500
    for level, v in enumerate([61, 109, 177]):
        m.ee[0x8061 + level * (10 if n.endswith("pk1") else 11)] = v
    return r


def trial(job):
    i, n, a, _ = job
    r = setup(job)
    m = r.m

    def wait(ms, key=None):
        if key:
            r.press(key)
        r.advance(r.time + ms)
        return m.pots[0]

    row = [n]
    d = dis(a)
    s = S[i]
    for k in ("flag_ram", "bypass"):
        row.append(
            " ".join(
                hex(pc)
                for pc, v in d.items()
                if s[k]
                and v.startswith("sb ")
                and v.endswith(hex(int(s[k], 16) - 0x8170) + "($gp)")
            )
        )
    row.append(
        " ".join(
            hex(pc)
            for pc, v in d.items()
            if v
            in (
                "j " + hex(0xD000000 + int(s["writer"], 16)),
                "jal " + hex(0xD000000 + int(s["writer"], 16)),
            )
        )
    )
    with r.cores(False):
        wait(2800)
        if i == 24:
            r.setptt(1)
            wait(350)
        row.append(wait(750, 9))
    r = setup(job)
    m = r.m
    with r.cores(False):
        wait(2800)
        wait(430, 17)
        count = next(j for j, v in enumerate(m.screen()) if "MANUAL" in v) - 1
        for _ in range(count):
            wait(430, 16)
        row.append(wait(650, 17))
        assert "MANUAL" in str(m.screen()), (n, m.screen())
        row.append(wait(800, 9))
        r.setptt(1)
        row.append(wait(1100))
        r.setptt(0)
        wait(600)
    return row


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build flag_stores bypass_stores writer_calls standby_tune manual_entry manual_tune manual_ptt".split()
        )
        for row in pool.map(trial, jobs(Path(sys.argv[1]))):
            w.writerow(row)
            f.flush()
