"""Observe stock 2K timer, stage flags, foreground wait and contact commands."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from unicorn.mips_const import UC_MIPS_REG_GP, UC_MIPS_REG_PC, UC_MIPS_REG_RA

from fine_switch import jobs, run


class Trace:
    def start(self, r, job):
        self.m = r.m
        self.gp = r.m.u.reg_read(UC_MIPS_REG_GP) & 65535
        self.old = job[1] == "17_05_11_A.pk1"
        self.keys = (
            [0x7FA4, 0x7EB1, 0x7FA7, 0x7EA7, 0x7EA9]
            if self.old
            else [
                0x7F5C,
                0x7E5F,
                0x7F60,
                0x7E4D,
                0x7E4F,
                0x7E66,
                0x7E61,
                0x7E65,
                0x7E62,
                0x7E64,
                0x7E63,
            ]
        )
        self.prev = None
        self.events = []

    def sample(self, r, t, s):
        if t > 315000:
            return

        def read(k):
            a = self.gp - k
            return self.m.c.get(a & ~3) >> (8 * (a % 4)) & 255

        pc = self.m.u.reg_read(UC_MIPS_REG_PC) & 0x3FFFF
        regs = [read(k) for k in self.keys]
        wait = (
            not self.old
            and 0x1EEC <= pc <= 0x1F50
            and self.m.u.reg_read(UC_MIPS_REG_RA) & 0x3FFFF == 0x1F3C
        )
        row = (*regs, *([""] * (11 - len(regs))), *s, int(wait))
        if row != self.prev:
            self.events.append(
                [t, *row, hex(pc), hex(self.m.u.reg_read(UC_MIPS_REG_RA) & 0x3FFFF)]
            )
            self.prev = row


def capture(task):
    job, us = task
    q = Trace()
    run(task, q)
    return [[job[1], us, *e] for e in q.events]


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    tasks = [
        (j, t)
        for j in jobs(Path(sys.argv[1]))
        if j[1] in ("17_05_11_A.pk1", "16_03_16_A_3s.pk1")
        for t in (100, 25, 10)
    ]
    with ProcessPoolExecutor(6) as p, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build step_us us remaining timer_ready tx_state keyed active restart stage1 stage2 stage3 L C RF1 alc P0 KIN KOUT x20 x21 x22 waiting pc_offset ra_offset".split()
        )
        for rows in p.map(capture, tasks):
            w.writerows(rows)
