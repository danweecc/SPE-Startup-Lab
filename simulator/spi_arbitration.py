"""Trace both stock queue producers and match every nonempty SPI exchange."""

import csv
import os
import struct
import sys
from collections import defaultdict, deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from unicorn import UC_HOOK_CODE
from unicorn.mips_const import UC_MIPS_REG_A0, UC_MIPS_REG_RA

from lab import BASE
from rf_gate import jobs, keyed


def calls(b, k):
    op = struct.pack("<I", 0xF400000 + k // 4)
    return [o for o in range(0, len(b), 4) if b[o : o + 4] == op]


def signature(b):
    # Keep instruction fields, masking RAM offsets only.
    return tuple(
        (
            op & 0xFFFF0000
            if op >> 26 in (36, 40) or op >> 26 == 9 and ((op >> 21) & 31) == 8
            else op
        )
        for (op,) in struct.iter_unpack("<I", b[0x18CC:0x1A14])
    )


class Monitor:
    def setup(self, job, r):
        self.events = []
        self.pops = []

        def pop(u, pc, size, side):
            self.pops.append(
                (
                    len(self.events),
                    r.elapsed // 36,
                    side,
                    pc - BASE == 0x1A0C,
                    u.reg_read(UC_MIPS_REG_A0) & 0xFFFFFFFF,
                )
            )

        def entry(u, pc, size, side):
            self.events.append(
                (
                    r.elapsed // 36,
                    side,
                    pc - BASE == 0x1970,
                    u.reg_read(UC_MIPS_REG_RA) - BASE - 8,
                    u.reg_read(UC_MIPS_REG_A0) & 0xFFFFFFFF,
                )
            )

        for side, c in enumerate([r.m, r.p]):
            for k in (0x1968, 0x1A0C):
                c.u.hook_add(UC_HOOK_CODE, pop, side, begin=BASE + k, end=BASE + k)
            for k in (0x18CC, 0x1970):
                c.u.hook_add(UC_HOOK_CODE, entry, side, begin=BASE + k, end=BASE + k)


def run(job):
    i, name, *images = job
    mon = Monitor()
    r = keyed(job, mon)
    with r.cores(False):
        r.delta = 18000
        for mask in (0, 2, 3, 1, 0):
            r.setptt(mask)
            r.advance(r.time + 350)
    q = [[deque(), deque()] for _ in images]
    stats = defaultdict(list)
    waiting = deque(mon.events)
    pending = [deque(), deque()]
    gaps = defaultdict(int)
    drops = defaultdict(int)
    last_drop = defaultdict(int)
    for count, now, side, h, w in mon.pops:
        if not w:
            continue
        while len(mon.events) - len(waiting) < count:
            us, s, prio, pc, word = waiting.popleft()
            fifo = q[s][prio]
            if len(fifo) == 63:
                oldest = fifo.popleft()[1]
                drops[s, prio, oldest] += 1
                last_drop[s, prio, oldest] = us
            fifo.append((us, pc, word))
        low, high = q[side]
        us, pc, x = q[side][h].popleft()
        assert x == w, (name, now, x, w)
        pending[side].append(
            (w, h, pc, us, now, int(h and bool(low) and low[0][0] < us))
        )
    for _, t, a, b, *_ in r.trace:
        for side, w in enumerate([a, b]):
            if not w:
                continue
            while True:
                x, h, pc, us, now, passed = pending[side].popleft()
                assert now <= round(t * 1000)
                if x == w:
                    break
                gaps[side, h, pc] += 1
            stats[side, h, pc].append((w >> 26, round(t * 1000) - us, passed, now - us))
    rows = []
    for side, b in enumerate(images):
        (pr,) = calls(b, 0x19CC)
        (normal,) = calls(b, 0x1928)
        assert 12 <= normal - pr <= 16
        for h, k in enumerate((0x18CC, 0x1970)):
            for pc in calls(b, k):
                a = stats[side, h, pc]
                rows.append(
                    [
                        name,
                        side + 1,
                        h,
                        hex(pc),
                        hex(pr),
                        hex(normal),
                        hex(int.from_bytes(b[pc + 4 : pc + 8], "little")),
                        " ".join(sorted(set(hex(x[0]) for x in a))),
                        len(a),
                        min((x[1] for x in a), default=""),
                        max((x[1] for x in a), default=""),
                        sum(x[2] for x in a),
                        max((x[3] for x in a), default=""),
                        gaps[side, h, pc],
                        drops[side, h, pc],
                        last_drop[side, h, pc],
                    ]
                )
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build cpu priority call priority_poll normal_poll delay_slot tags words min_us max_us passed_older queue_max_us unmatched overflow last_drop_us".split()
        )
        builds = list(jobs(Path(sys.argv[1])))
        assert len({signature(b) for j in builds for b in j[2:]}) == 1
        for rows in pool.map(run, builds):
            w.writerows(rows)
            f.flush()
