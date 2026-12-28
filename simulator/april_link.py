"""Trace original CPU1 CAT configuration with two saved Icom inputs."""

import csv
import os
import sys
from pathlib import Path

from core_matrix import jobs
from rx28 import configured


def probe(job, seed):
    r = configured(job, True, True)
    with (Path(__file__).resolve().parents[1] / "evidence" / ("cat-saves.csv")).open() as f:
        rows = list(csv.DictReader(f))
    for side in range(2):
        x = next(
            x
            for x in rows
            if x["file"] == job[1]
            and x["radio"] == "ICOM"
            and int(x["input"]) == side + 1
            and x["rate"] == "9600"
        )
        start = 0x8029 + 27 * side
        r.m.ee[start : start + 27] = bytes.fromhex(x["block"])
        r.m.ee[0x80E4 + side] = seed
    r.advance(3000)
    return [
        job[1],
        hex(seed),
        r.m.ee[0x80E4:0x80E6].hex(),
        *[
            " ".join(sorted({hex(t[2]) for t in r.trace if t[2] >> 26 == k}))
            for k in (33, 34)
        ],
        bytes(r.p.tx[1]).hex(),
        bytes(r.p.tx[0]).hex(),
    ]


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    w = csv.writer(sys.stdout, lineterminator="\n")
    w.writerow(
        ["file", "seed", "ee_after", "input1_spi", "input2_spi", "uart2", "uart1"]
    )
    for j in jobs(Path(sys.argv[1])):
        if j[0] in (29, 31):
            for seed in (255, 164):
                w.writerow(probe(j, seed))
