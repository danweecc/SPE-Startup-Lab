"""Offline application startup register traces and adjacent direct-address scan."""
import csv
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from struct import iter_unpack

from core_matrix import jobs
from rx28 import configured
from continuous import PC, IO
from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MEM_READ


def direct(buf):
    # Recognise LUI, immediate copies/adds and constant-base loads/stores.
    reg = {0: 0}
    sites = []
    words = [w for (w,) in iter_unpack("<I", buf)]
    for n, w in enumerate(words):
        if n >= 2 and words[n-2] == 0x03e00008:
            reg = {0: 0}
        op, a, b = w >> 26, (w >> 21) & 31, (w >> 16) & 31
        imm = w & 65535
        signed = imm - (65536 if imm >= 32768 else 0)
        base = reg.get(a)
        if 32 <= op < 48 and base is not None:
            addr = ((base + signed) & 0x1fffffff) - IO
            if 0 <= addr < 16 or 0xf600 <= addr < 0xf620:
                sites.append(f"{4*n:x}/{addr:x}/{op:x}")
        if op == 15:
            reg[b] = imm << 16
        elif op in (9, 13) and base is not None:
            reg[b] = base + signed if op == 9 else base | imm
        elif op == 0:
            reg.pop((w >> 11) & 31, None)
        elif 8 <= op < 16 or 32 <= op < 40:
            reg.pop(b, None)
        elif op in (2, 3):
            reg.clear()
        reg[0] = 0
    # Some CPU2 builds retain the RSWRST base in a saved register
    # beyond this short constant scan. Verify the neighbouring opcode too.
    reads = [int(v.split("/")[0], 16)//4 for v in sites if v.endswith("/f610/23")]
    assert len(reads) == 1
    rd = reads[0]
    assert words[rd+1] == 0x1000ffff
    store, = [n for n in (rd-1, rd-2) if words[n] & 0xfc00ffff == 0xac00f618]
    return f"{4*store:x}/f618/2b {4*rd:x}/f610/23"


def probe(args):
    job, seed = args
    r = configured(job, cat=True, tuner=True)
    results = []
    for chip in (r.m, r.p):
        chip.c.put(IO + 0xf600, seed)
        hits = Counter()
        registers = {}
        results.append((hits, registers))

        def tap(u, op, a, size, v, user):
            counts, last = user
            k = a - IO
            if 0x5a00 <= k < 0x5a40:
                if op != UC_MEM_READ and k in (0x5a00, 0x5a30):
                    last[k] = hex(v)
                return
            pc = u.reg_read(PC) & 0x7ffff
            counts[(k, pc, "read" if op == UC_MEM_READ else hex(v))] += 1

        for low, high in ((0, 15), (0xf600, 0xf61f), (0x5a00, 0x5a0f), (0x5a30, 0x5a3f)):
            chip.u.hook_add(UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE, tap,
                            results[-1], begin=IO+low, end=IO+high)
    r.advance(3100)
    rows = []
    for i, (counts, last) in enumerate(results):
        events = " ".join(f"{k:x}/{pc:x}/{v}/{n}" for (k, pc, v), n in counts.items())
        rows.append([job[1], i+1, hex(seed), last.get(0x5a00), last.get(0x5a30),
                     sum(counts.values()), events, direct(job[i+2]) if seed == 1 else ""])
    return rows


if __name__ == "__main__":
    with open(sys.argv[2], "w", newline="") as f, ProcessPoolExecutor(5) as pool:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build cpu RCON SPI2CON BRG accesses events direct".split())
        for rows in pool.map(probe, [(j, s) for j in jobs(Path(sys.argv[1])) for s in (1, 0x10)]):
            w.writerows(rows)
            f.flush()
