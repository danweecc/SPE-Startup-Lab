"""Observe the first application writes, without inferring reset latch contents."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from core_matrix import jobs
from rx28 import configured
from reset_pads import ResetPads
from continuous import IO, PC
from unicorn import UC_HOOK_MEM_WRITE


def trace(job):
    r = configured(job)
    def attach(c):
        pads = ResetPads()

        def capture(u, op, address, size, value, _):
            pads.write(address - IO, value, u.reg_read(PC) & 0x7ffff)

        for a, b in [(0x86040, 0x8607f), (0x86140, 0x8617f), (0x9060, 0x906f)]:
            c.u.hook_add(UC_HOOK_MEM_WRITE, capture, begin=IO+a, end=IO+b)
        return pads

    main, peer = attach(r.m), attach(r.p)
    r.advance(20)
    def events(pad):
        return " ".join(f"{pc:x}/{off:x}/{v:x}/{state}" for pc, off, v, state in pad.events)
    return [job[1], events(main.f), main.f.level(2), events(peer.b),
            peer.b.level(0x4000), peer.b.level(0x8000), hex(peer.b.digital)]


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build F_events RF1 B_events RB14 RB15 peer_pcfg".split())
        w.writerows(pool.map(trace, jobs(Path(sys.argv[1]))))
