"""Trace actual stock PMP accesses in the offline sequential pair."""

import sys, os, json, gzip
from collections import Counter
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MEM_READ
from unicorn.mips_const import UC_MIPS_REG_PC
from core_matrix import jobs
from parallel_matrix import configured


class Trace:
    def __init__(self, c):
        self.c = c
        self.addr = 0
        self.cfg = []
        self.div = set()
        self.log = []
        self.ports = Counter()
        self.args = []
        self.init = []
        self.commands = Counter()
        self.reads = Counter()
        self.widths = Counter()
        c.u.hook_add(
            UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE,
            self.hook,
            begin=0x1F807000,
            end=0x1F80707F,
        )

    def hook(self, u, op, a, size, v, _):
        k = a - 0x1F807000
        if op == UC_MEM_READ:
            self.reads[f"{k:02x}/{self.addr}"] += 1
        elif k == 0x20:
            self.addr = v & 7
        elif k == 0x40:
            if not self.div:
                self.div.add(1 << ((self.c.c.get(0x1F80F000) >> 19) & 3))
            self.ports[str(self.addr)] += 1
            self.widths[str(size)] += 1
            self.log.append((self.addr, v & 255))
            if self.addr == 4:
                self.args.append(v & 255)
            elif self.addr == 5:
                self.commands[f"{v:02x}"] += 1
                if v not in (0x24, 0xC0, 0xC4, 0x21) or len(self.init) < 18:
                    self.init.append((f"{v:02x}", bytes(self.args).hex()))
                self.args.clear()
        else:
            self.cfg.append((hex(u.reg_read(UC_MIPS_REG_PC)), hex(k), hex(v)))


def run(job):
    r = configured(job)
    if os.environ.get("SPE_LCD_HZ"):
        lcd = r.m.timed_lcd.lcd
    m, p = Trace(r.m), Trace(r.p)
    phases = {}

    def advance(label, ms):
        before = len(m.log)
        reads = sum(m.reads.values())
        prior = m.commands.copy()
        r.advance(r.time + ms)
        phases[label] = dict(
            screen=r.m.screen(),
            ms=ms,
            tx=len(m.log) - before,
            reads=sum(m.reads.values()) - reads,
            commands=m.commands - prior,
        )

    with r.cores(False):
        advance("boot", 2100)
        if "Standby" not in "".join(r.m.screen()):
            advance("settle", 7400)
        if "Standby" not in "".join(r.m.screen()):
            raise RuntimeError((job[1], r.m.screen()))
        for label, cmd, ms in [
            ("status", 144, 100),
            ("lcd", 128, 250),
            ("band+", 3, 400),
            ("band-", 2, 400),
            ("antenna", 4, 400),
        ]:
            r.command(cmd)
            advance(label, ms)
        for value in (1, 0):
            r.setptt(value)
            advance("ptt" + str(value), 100)
        r.command(17)
        advance("set", 400)
    if len(sys.argv) > 2:
        with gzip.open(
            Path(sys.argv[2]).with_name(f"{Path(sys.argv[2]).stem}-{job[0]:02}.bus.gz"),
            "wb",
        ) as f:
            f.write(bytes(addr for addr, v in m.log))
            f.write(bytes(v for addr, v in m.log))
    if os.environ.get("SPE_LCD_HZ"):
        from lab import picture

        assert len(picture(r.m)) > 46080
    timed = (
        dict(
            osc=lcd.osc,
            early=lcd.early,
            busy=lcd.busy,
            polls=lcd.polls,
            accepted=lcd.accepted,
        )
        if os.environ.get("SPE_LCD_HZ")
        else {}
    )
    return dict(
        div=list(m.div),
        timed=timed,
        id=job[0],
        name=job[1],
        cfg=m.cfg,
        init=m.init[:36],
        ports=m.ports,
        widths=m.widths,
        reads=m.reads,
        commands=m.commands,
        peer=[p.cfg, p.ports, p.reads],
        phases=phases,
        final=[hex(r.m.c.get(0x1F807000 + i)) for i in (0, 80)],
        writes=r.m.writes,
    )


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    seq = list(jobs(Path(sys.argv[1])))
    if len(sys.argv) == 2:
        print(run(seq[0]))
    else:
        with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w") as f:
            for item in pool.map(run, seq):
                print(json.dumps(item), file=f, flush=True)
