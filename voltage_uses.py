"""Identify direct GP-relative reads of the CPU1 converted V PA word."""

import csv
import sys
from pathlib import Path

from core_matrix import jobs
from rails_map import dis, fields


def scan(job):
    _, name, code, _ = job
    z = dis(code)
    key = hex(fields(z)["V"]) + "($gp)"
    loads = [
        k
        for k, v in z.items()
        if v.startswith(("lhu ", "lh ")) and v.endswith(", " + key)
    ]
    for k in loads:
        tail = [z.get(j, "") for j in range(k + 4, k + 48, 4)]
        deadband = (
            sum(v.startswith("addiu ") and v.endswith(", 2") for v in tail[:4]) == 2
            and sum(v.startswith("slt ") for v in tail[:6]) == 2
        )
        yield [
            name,
            hex(k),
            key,
            int(deadband),
            int(tail[0].startswith("sltiu ") and tail[0].endswith(", 0x1e")),
        ]


if __name__ == "__main__":
    with open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build load GP_offset two_counts_check below_30".split())
        for job in jobs(Path(sys.argv[1])):
            w.writerows(scan(job))
