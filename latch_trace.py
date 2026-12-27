"""Offline CPU1 PMP trace. Preserve the complete address on every bus cycle."""

from lcd_bus_trace import Trace, jobs, configured, UC_MEM_READ, UC_MIPS_REG_PC
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys, json, os


class Latch(Trace):
    def __init__(self, m):
        self.raw = 0
        self.last = None
        self.events = []
        self.cycles = Counter()
        self.example = []
        self.phase = ""
        super().__init__(m)

    def hook(self, u, op, a, size, v, data):
        k = a - 0x1F807000
        if k == 32 and op != UC_MEM_READ:
            self.raw = v & 255
        if k == 64:
            tag = f"{self.raw:02X}" + ("R" if op == UC_MEM_READ else "W")
            pc = u.reg_read(UC_MIPS_REG_PC)
            self.cycles[f"{tag}@{pc:08X}"] += 1
            if self.last != (self.raw & 252):
                self.events.append([self.phase, self.c.now // 36000, tag])
                self.last = self.raw & 252
            if len(self.example) < 32:
                self.example.append(
                    [tag, hex(pc), None if op == UC_MEM_READ else v & 255]
                )
        super().hook(u, op, a, size, v, data)


def trial(job):
    r = configured(job, tuner=True)
    m = r.m
    t = Latch(m)
    phases = {}

    def step(label, ms, k=None):
        t.phase = label
        if k:
            ms = max(ms, r.key_duration(k) + 500)
            r.press(k)
        r.advance(r.time + ms)
        phases[label] = [hex(t.raw), "".join(m.screen()).strip()[:68]]

    with r.cores(False):
        step("boot", 2100)
        if "Standby" not in "".join(m.screen()):
            step("settle", 7400)
        if "--power" in sys.argv:
            r.setptt(1)
            step("through", 350)
            r.setptt(0)
            step("receive", 500)
            step("off", 1700, 10)
            return dict(name=job[1], phases=phases, events=t.events, cycles=t.cycles)
        step("SET", 650, 17)
        step("DISPLAY", 700, 12)
        step("TUNE", 850, 9)
        step("cancel", 800, 9)
        step("OPERATE", 850, 13)
        r.setptt(1)
        step("PTT", 300)
        r.board.faults.add("Drive trip")
        step("trip", 1800)
        r.setptt(0)
        r.board.faults.clear()
        step("release", 900)
    return dict(
        name=job[1],
        phases=phases,
        events=t.events,
        cycles=t.cycles,
        example=t.example,
        commands=t.commands,
        init=t.init[:25],
    )


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    seq = list(jobs(Path(sys.argv[1])))
    if len(sys.argv) == 2:
        print(json.dumps(trial(seq[7] if len(seq) > 7 else seq[0])))
    else:
        with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w") as f:
            for item in pool.map(trial, seq):
                print(json.dumps(item), file=f, flush=True)
