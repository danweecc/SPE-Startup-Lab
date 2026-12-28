"""Offline peer control, slow protection and thermal overrides."""

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from unicorn import UC_HOOK_MEM_WRITE

from checkpoint import Checkpoint
from core_matrix import jobs
from lab import BASE, IO, PC
from rx28 import configured


def trial(job):
    r = configured(job, tuner=True)
    m, p = r.m, r.p
    stats = {}
    edges = []
    changes = []
    tags = []
    last = None

    def record(u, op, a, size, v, _):
        nonlocal last
        if a == IO + 0x86160 and last != v & 1:
            last = v & 1
            changes.append([r.time - start, hex(u.reg_read(PC) - BASE), last])

    start = 0
    p.u.hook_add(UC_HOOK_MEM_WRITE, record, begin=IO + 0x86160, end=IO + 0x86163)

    def phase(name, ms, force=None):
        nonlocal start, changes, edges, tags, last
        start = r.time
        changes = []
        edges = []
        tags = []
        last = p.lines.get(5, 0) & 1

        def sample():
            cur = [
                p.lines.get(5, 0) & 1,
                m.lines.get(5, 0) >> 1 & 1,
                m.lines.get(0, 0) >> 7 & 1,
                m.lines.get(0, 0) >> 6 & 1,
                m.lines.get(6, 0) >> 13 & 1,
                *m.pots,
                p.lines.get(6, 0) & 3,
            ]
            if not edges or edges[-1][1:] != cur:
                edges.append([r.time - start, *cur])

        sample()
        while r.time < start + ms:
            r.step()
            if p.spi and p.spi[0] >> 26 == 0x23:
                if force is not None:
                    p.spi[0] = (p.spi[0] & ~0xC0) | (force << 6)
                code = (p.spi[0] >> 6) & 3
                if not tags or code != tags[-1][1]:
                    tags.append([r.time - start, code])
            sample()
        stats[name] = [
            edges,
            tags,
            changes,
            " ".join(" ".join(m.screen()).replace("~", " ").split()),
        ]

    with r.cores(False):
        r.advance(2200)
        if "Standby" not in "".join(m.screen()):
            r.advance(9600)
        m.adc[5] = 75
        phase("idle", 450)
        if job[1].endswith("pk4"):
            for j in range(2):
                r.press(11, hold=125)
                phase("power" + str(j), 600)
        r.press(13, hold=125)
        phase("operate", 800)
        r.setptt(1)
        phase("key", 500)
    cp = Checkpoint(r)
    for name in ["low_out", "overV", "hot", "rf_loss", "link", "swr", "drive"]:
        cp.restore()
        with r.cores(False):
            m.adc[:5] = [220, 10, 220, 10, 140]
            p.adc[1:3] = [480, 530 if job[1].endswith("pk4") else 20]
            phase("pre_" + name, 400)
            if name == "low_out":
                m.adc[0] = m.adc[2] = 0
                p.adc[2] = 800 if job[1].endswith("pk4") else 250
            if name == "overV":
                p.adc[1] = 950
            if name == "hot":
                m.adc[5] = 253
            if name == "link":
                r.link = False
            if name == "rf_loss":
                m.adc[:5] = [0] * 5
            if name == "swr":
                r.board.faults.add("SWR trip")
            if name == "drive":
                r.board.faults.add("Drive trip")
            phase(name, 4600 if name in ("low_out", "hot", "overV", "link") else 1100)
    cp.restore()
    with r.cores(False):
        r.setptt(0)
        phase("rx", 500)
        for code in (0, 1, 3, 2, 0):
            phase("rx" + str(code), 450, code)
            r.setptt(1)
            phase("tx" + str(code), 350, code)
            r.setptt(0)
            phase("off" + str(code), 350, code)
        if job[1].endswith("pk4"):
            phase("normal", 400)
            m.adc[5] = 245
            phase("hot_rx", 3000)
    return {"name": job[1], "rows": stats}


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w") as f:
        for row in pool.map(trial, jobs(Path(sys.argv[1]))):
            print(json.dumps(row), file=f, flush=True)
