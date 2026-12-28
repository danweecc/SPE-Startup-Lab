"""Capture stock P0 entry RAM, replay normal power selection to the SPI writer."""

import csv
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import unicorn.mips_const as regs
from core_matrix import jobs
from fw import dis
from rx28 import configured
from unicorn import UC_ARCH_MIPS, UC_HOOK_CODE, UC_MODE_MIPS32, Uc
from unicorn.mips_const import (
    UC_MIPS_REG_A0,
    UC_MIPS_REG_GP,
    UC_MIPS_REG_PC,
    UC_MIPS_REG_RA,
    UC_MIPS_REG_SP,
)

ROOT = Path(__file__).resolve().parents[1]


def rows(path):
    with (ROOT / path).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


BASE = 0x9D000000


def trial(job):
    i, n, a, b = job
    g = rows("evidence/history-guards.csv")[i]
    d = dis(a)
    k = int(g["max_pc"], 16)
    spi = int(g["spi"], 16)
    entry = max(x for x in range(k - 3000, k, 4) if d.get(x) == "jr $ra") + 8
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    m.adc[5] = p.adc[0] = p.adc[8] = 75
    p.adc[1] = 500
    snapshots = []

    def snap(u, pc, size, user):
        snapshots.append((bytes(u.mem_read(0, 65536)), u.reg_read(UC_MIPS_REG_GP)))

    m.u.hook_add(UC_HOOK_CODE, snap, begin=BASE + entry, end=BASE + entry)
    table = {
        int(x["ram"], 16): x
        for x in rows("evidence/history-fields.csv")
        if x["file"] == n and x["field"].startswith("P0 ")
    }
    u = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32)
    for loc, size in [(0, 65536), (0x1D000000, 0x80000), (0x1F800000, 0x90000)]:
        u.mem_map(loc, size)
    u.mem_write(0x1D000000, a)
    (converter,) = [
        x - 4
        for x, v in d.items()
        if v.endswith(", 0x142")
        and any(d.get(x + j, "").endswith(", 0x22b") for j in range(4, 29, 4))
    ]
    u.reg_write(UC_MIPS_REG_RA, BASE + 0x60000)
    for raw in range(1024):
        u.reg_write(UC_MIPS_REG_A0, raw)
        u.emu_start(BASE + converter, BASE + 0x60000, count=100)
        assert u.reg_read(UC_MIPS_REG_PC) == BASE + 0x60000
        assert u.reg_read(regs.UC_MIPS_REG_V0) == min(150, (322 * raw + 555) // 1000), (
            n,
            raw,
        )
    reads = []

    def log(uc, pc, size, data):
        if not logging:
            return
        hit = re.match(r"l(bu|hu) .*?, (.*?)\(\$(\w+)\)", d.get(pc - BASE, ""))
        if hit:
            w = 1 if hit[1] == "bu" else 2
            x = (
                uc.reg_read(getattr(regs, "UC_MIPS_REG_" + hit[3].upper()))
                + int(hit[2] or "0", 0)
            ) & 65535
            reads.append((x, w, int.from_bytes(uc.mem_read(x, w), "little")))

    out = []

    def run():
        u.reg_write(UC_MIPS_REG_GP, gp)
        u.reg_write(UC_MIPS_REG_RA, BASE + 0x60000)
        u.reg_write(UC_MIPS_REG_SP, 0xA0007000)
        u.emu_start(BASE + entry, BASE + spi - 68, count=12000)
        assert u.reg_read(UC_MIPS_REG_PC) == BASE + spi - 68, (
            i,
            hex(u.reg_read(UC_MIPS_REG_PC)),
        )
        return u.reg_read(UC_MIPS_REG_A0)

    u.hook_add(UC_HOOK_CODE, log)
    with r.cores(False):
        r.advance(2800)
        r.press(13)
        for step in range(5):
            if step:
                r.press(11)
            r.advance(r.time + 650)
            level = r.board.power_index
            if level in [x["level"] for x in out]:
                continue
            mem, gp = snapshots[-1]
            u.mem_write(0, mem)
            reads.clear()
            logging = True
            v = run()
            logging = False
            assert v == m.pots[0], (i, v, m.pots[0], reads)
            cell = next(x for x, w, val in reads if x in table)
            field = table[cell]
            t = next((x for x, w, val in reads if w == 2), None)
            idx = next(
                x
                for x, w, val in (reads[3:] if i == 24 else reversed(reads))
                if val == 2 and x != cell
            )
            assert field["field"].endswith(" 2"), (i, reads)

            def test(temp, code, band=2):
                if t:
                    u.mem_write(t, temp.to_bytes(2, "little"))
                u.mem_write(idx, bytes([band]))
                u.mem_write(cell + 3 * (band - 2), bytes([code]))
                return run()

            curve = [120 - test(temp, 120) for temp in range(151)]
            steps = " ".join(
                f"{j}={z}" for j, z in enumerate(curve) if not j or z != curve[j - 1]
            )
            wrap = test(0, 5)
            diff = []
            for band in range(10 if n.endswith("pk1") else 11):
                for temp in (0, 21, 24, 30, 35, 45, 80):
                    for code in (60, 151, 250):
                        a0 = test(temp, code, band)
                        if a0 != code - curve[temp]:
                            diff.append((band, temp, code, a0))
            extra = ""
            if reads[-1][0] != cell:
                x = reads[-1][0]
                u.mem_write(x, bytes([7]))
                extra = f"{x:#x}={test(24, 120)}"
            assert not diff and curve[35:] == [0] * 116
            u.mem_write(0, mem)
            state, side, flag = [x for x, w, val in reads[:3]]
            bypass = (
                reads[3][0]
                if len(reads) > 3 and reads[3][0] < 0x600 and reads[3][1] == 1
                else None
            )
            ret = next(y for y in range(k, k + 3500, 4) if d.get(y) == "jr $ra")
            loads = {
                (gp + int(d[x].split()[2].split("(")[0], 0)) & 65535
                for x in range(entry, ret, 4)
                if d[x].startswith("lhu ") and d[x].endswith("($gp)")
            }
            assert len(loads) <= 1 and (not t or t in loads), (n, t, loads)
            sensor = next(iter(loads), None)
            stop = u.hook_add(
                UC_HOOK_CODE,
                lambda uc, *args: uc.emu_stop(),
                begin=BASE + ret,
                end=BASE + ret,
            )
            paths = {}
            for st in range(32):
                u.mem_write(state, bytes([st]))
                for flag_value in range(2):
                    u.mem_write(flag, bytes([flag_value]))
                    for mode in range(2 if bypass else 1):
                        if bypass:
                            u.mem_write(bypass, bytes([mode]))
                        codes = []
                        for temp in (0, 24, 40):
                            if sensor:
                                u.mem_write(sensor, temp.to_bytes(2, "little"))
                            u.reg_write(UC_MIPS_REG_GP, gp)
                            u.reg_write(UC_MIPS_REG_RA, BASE + 0x60000)
                            u.emu_start(BASE + entry, BASE + spi - 68, count=12000)
                            pc = u.reg_read(UC_MIPS_REG_PC) - BASE
                            assert pc in (ret, spi - 68), (i, st, hex(pc), hex(ret))
                            if pc == ret:
                                break
                            codes.append(str(u.reg_read(UC_MIPS_REG_A0)))
                        if codes:
                            paths.setdefault("/".join(codes), []).append(
                                f"{st}.{flag_value}.{mode}"
                            )
            u.hook_del(stop)
            out.append(
                dict(
                    id=i,
                    file=n,
                    level=level,
                    state_ram=hex(state),
                    flag_ram=hex(flag),
                    bypass=hex(bypass) if bypass else "",
                    branches=" ".join(
                        key + ":" + ",".join(v) for key, v in paths.items()
                    ),
                    converter=hex(converter),
                    entry=hex(entry),
                    writer=hex(spi - 68),
                    ee=field["ee"],
                    base=mem[cell],
                    temp_ram=hex(t) if t else "",
                    temp=mem[t] if t else "",
                    command=v,
                    steps=steps,
                    cold5=wrap,
                    extra=extra,
                    diffs=len(diff),
                    example=str(diff[:1]),
                )
            )
    temp_ram = next((int(x["temp_ram"], 16) for x in out if x["temp_ram"]), None)
    if temp_ram:
        vals = []
        with r.cores(False):
            for raw in (60, 90, 120, 150):
                m.adc[5] = raw
                r.advance(r.time + 1100)
                vals.append(int.from_bytes(m.u.mem_read(temp_ram, 2), "little"))
        for row in out:
            row["adc5"] = str(vals)
    else:
        for row in out:
            row["adc5"] = ""
    assert len(out) == (2 if n.endswith("pk5") else 3)
    return out


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        for i, group in enumerate(pool.map(trial, jobs(Path(sys.argv[1])))):
            if not i:
                writer = csv.DictWriter(
                    f, fieldnames=list(group[0]), lineterminator="\n"
                )
                writer.writeheader()
            writer.writerows(group)
