"""Offline execution of EEPROM address packing and reset loops."""

import sys, csv
from pathlib import Path
import settings
from fw import dis
from core_matrix import jobs
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_HOOK_CODE
from unicorn.mips_const import (
    UC_MIPS_REG_A0 as A,
    UC_MIPS_REG_A1 as V,
    UC_MIPS_REG_SP as SP,
    UC_MIPS_REG_PC as PC,
    UC_MIPS_REG_S1 as S1,
    UC_MIPS_REG_S2 as S2,
    UC_MIPS_REG_RA as RA,
)
from state_backup import masks, routes
from tune_tables import tables

BASE = 0x9D000000


def entries(d):
    for k, s in d.items():
        if s.startswith("ext ") and s.endswith(", $a0, 8, 7"):
            starts = [
                j
                for j in range(k - 48, k, 4)
                if d.get(j, "").startswith("lui ") and d[j].endswith(", 3")
            ]
            if starts:
                yield max(starts)


def check(job):
    i, name, b, c = job
    d = dis(b)
    funcs = list(entries(d))
    assert len(funcs) == (2 if i == 24 else 3), funcs
    u = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32)
    u.mem_map(0, 65536)
    u.mem_map(0x1D000000, 0x80000)
    u.mem_write(0x1D000000, b)
    u.mem_map(0x1F800000, 0x100000)
    for j, f in enumerate(funcs):
        stop = next(k for k in range(f, f + 200, 4) if d[k].startswith("jal "))
        for a in [0, 1, 0x7FFF, 0x40000] + [32768 * x + 0x7FC0 for x in range(8)]:
            u.reg_write(SP, 0xA000F000)
            u.reg_write(A, a)
            u.reg_write(V, 90)
            u.emu_start(BASE + f, BASE + stop)
            n = 0 if j == len(funcs) - 1 else 64 if j else 1
            header = u.mem_read((u.reg_read(SP) & 65535) + 16, 3 + n)
            assert (
                header
                == bytes([160 | ((a >> 14) & 14), (a >> 8) & 127, a & 255]) + b"Z" * n
            ), (hex(f), hex(a), header[:6])
    pages = []
    sites = []
    byte_reset = []
    if i == 24:
        # Start just after display/init calls, preserving their caller's s1/s2.
        assert d[0xEBD0] == "ori $s1, $zero, 0x8001" and d[0xEBF4] == "move $s2, $zero"
        u.reg_write(S1, 0x8001)
        u.reg_write(S2, 0)

        def single(cpu, pc, size, _):
            assert cpu.reg_read(V) == 255
            byte_reset.append(cpu.reg_read(A))
            cpu.reg_write(PC, cpu.reg_read(RA))

        u.ctl_flush_tb()
        u.hook_add(UC_HOOK_CODE, single, begin=BASE + funcs[0], end=BASE + funcs[0])
        u.emu_start(BASE + 0xEBF8, BASE + 0xED44, count=3000)
        assert (
            set(range(0x8001, 0x8029)) <= set(byte_reset) and max(byte_reset) == 0x80DC
        )
    if len(funcs) == 3:
        sites = [
            k
            for k, s in d.items()
            if s.startswith(("jal ", "j "))
            and int(s.split()[-1], 0) & 0x7FFFF == funcs[1]
        ]
        assert len(sites) == 2, sites

        def trap(cpu, pc, size, _):
            pages.append((cpu.reg_read(A), cpu.reg_read(V)))
            cpu.reg_write(PC, cpu.reg_read(RA))

        u.ctl_flush_tb()
        u.hook_add(UC_HOOK_CODE, trap, begin=BASE + funcs[1], end=BASE + funcs[1])
        u.emu_start(
            BASE
            + max(
                k
                for k in range(sites[0] - 32, sites[0], 4)
                if d[k].startswith("lui ") and d[k].endswith(", 1")
            ),
            BASE + sites[-1] + 28,
            count=25000,
        )
        assert pages == [(a, 255) for a in range(65536, 131072, 64)], (
            pages[:2],
            len(pages),
            pages[-2:],
        )
    slots = sorted({r[4] for r in tables()[0][i]})
    pg = {a // 64 for a, _ in masks(i)} | {
        k // 64 for a in routes(slots) for k in range(a, a + 3)
    }
    return dict(
        profile=i,
        build=name,
        write=hex(funcs[0]),
        read=hex(funcs[-1]),
        fill=hex(funcs[1]) if sites else "",
        cpu2_matches=len(list(entries(dis(c)))),
        header_tests=12 * len(funcs),
        reset_sites="/".join(map(hex, sites)),
        reset_pages=len(pages),
        legacy_bytes="/".join(map(hex, byte_reset)),
        mapped_pages=len(pg),
        journal_bytes=64 * (len(pg) + 2),
    )


if __name__ == "__main__":
    with open(sys.argv[2], "w", newline="") as f:
        for job in jobs(Path(sys.argv[1])):
            row = check(job)
            if not f.tell():
                w = csv.DictWriter(f, fieldnames=row)
                w.writeheader()
            w.writerow(row)
            f.flush()
    with open(sys.argv[2]) as result:
        assert len(list(csv.DictReader(result))) == 37
