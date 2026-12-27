"""Collect stock GPIO direction and latch transitions during the I/O survey."""

import csv
import os
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from unicorn.mips_const import UC_MIPS_REG_PC

import io_survey as io


class Sites(io.Trace):
    def __init__(self, c):
        self.pc = defaultdict(set)
        super().__init__(c)

    def tap(self, u, op, a, size, v, data):
        bank, k = divmod(a - io.IO - 0x86000, 64)
        old = self.lat[bank]
        super().tap(u, op, a, size, v, data)
        changed = (old ^ self.lat[bank]) & self.out[bank] & ~self.d[bank]
        if changed:
            pc = u.reg_read(UC_MIPS_REG_PC) & 0xFFFFFF
            while changed:
                bit = changed.bit_length() - 1
                self.pc[bank, bit].add(pc)
                changed ^= 1 << bit

    def result(self):
        for bank in range(7):
            for bit in range(16):
                direction = "/".join(
                    s
                    for s, mask in [("in", self.inp), ("out", self.out)]
                    if mask[bank] >> bit & 1
                )
                if direction:
                    yield (
                        f"R{chr(65 + bank)}{bit}",
                        direction,
                        " ".join(f"+{a:X}" for a in sorted(self.pc[bank, bit])),
                    )


def collect(job):
    r = io.survey(job, Sites)
    return [
        [job[1], cpu, *row]
        for cpu, key in [("CPU1", "M"), ("CPU2", "P")]
        for row in r[key]
    ]


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["build", "cpu", "pin", "direction", "edges"])
        for batch in pool.map(collect, io.jobs(Path(sys.argv[1]))):
            w.writerows(batch)
