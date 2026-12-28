"""Exhaust the 10-bit AN1 domain in each stock CPU1 conversion routine."""

import csv
import hashlib
import sys
from pathlib import Path

from unicorn import UC_ARCH_MIPS, UC_MODE_MIPS32, Uc
from unicorn.mips_const import (
    UC_MIPS_REG_A0,
    UC_MIPS_REG_GP,
    UC_MIPS_REG_PC,
    UC_MIPS_REG_RA,
    UC_MIPS_REG_V0,
)

from calibration import profiles
from core_matrix import jobs
from rail_feedback import tenths
from rails_map import dis, fields


def test(job):
    _, name, b, _ = job
    t = profiles()[hashlib.sha256(b).hexdigest()]["t"]
    items = {x["field"]: x for x in t["rows"]}
    z = dis(b)
    f = fields(z)
    gp = 65536 + int(z[0x102C].split()[-1], 0)
    gain = items.get("V gain")
    u = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32)
    u.mem_map(0, 65536)
    u.mem_map(0x1D000000, 0x80000)
    u.mem_write(0x1D000000, b)
    u.reg_write(UC_MIPS_REG_GP, 0xA0000000 + gp)
    stop = 0x9D070000
    u.reg_write(UC_MIPS_REG_RA, stop)
    for trim in sorted({800, 1000, 1200, gain["fallback"]}) if gain else [1000]:
        if gain:
            u.mem_write(gain["ram"], trim.to_bytes(2, "little"))
        for n in range(1024):
            u.reg_write(UC_MIPS_REG_A0, n)
            u.emu_start(0x9D000000 + f["vc"], stop, count=50)
            if u.reg_read(UC_MIPS_REG_PC) != stop or u.reg_read(
                UC_MIPS_REG_V0
            ) != tenths(n, trim):
                raise ValueError((name, trim, n, u.reg_read(UC_MIPS_REG_V0)))
        yield [
            name,
            hex(f["vc"]),
            hex(gp + f["v"]),
            hex(gp + f["V"]),
            hex(gain["ram"]) if gain else "",
            hex(items["P1 LOW"]["ram"]) if "P1 LOW" in items else "",
            trim,
            1024,
        ]


if __name__ == "__main__":
    with open(sys.argv[2], "w", newline="") as stream:
        w = csv.writer(stream, lineterminator="\n")
        w.writerow("build converter raw_ram V_ram trim_ram p1_ram gain matched".split())
        for job in jobs(Path(sys.argv[1])):
            w.writerows(test(job))
