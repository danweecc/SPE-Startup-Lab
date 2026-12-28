"""Offline P0 writer and flag traces on disposable stock pairs."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import unicorn.mips_const as regs
from core_matrix import jobs
from fw import dis
from rx28 import configured
from unicorn import UC_HOOK_CODE
from unicorn.mips_const import UC_MIPS_REG_A0, UC_MIPS_REG_GP, UC_MIPS_REG_RA

ROOT = Path(__file__).resolve().parents[1]
with (ROOT / "hardware/p0-study/stock.csv").open() as f:
    S = {int(r["id"]): r for r in csv.DictReader(f)}


def probe(args):
    job, case = args
    i, n, a, b = job
    s = S[i]
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    m.adc[5] = p.adc[0] = p.adc[8] = 75
    p.adc[1] = 500

    def read(k):
        return m.u.mem_read(int(s[k], 16), 1)[0] if s[k] else ""

    def bits():
        return [read(k) for k in ("state_ram", "flag_ram", "bypass")]

    res = []
    events = []
    d = dis(a)

    def record(u, pc, size, user):
        k, reg = user
        val = u.reg_read(reg) & 255
        where = (u.reg_read(UC_MIPS_REG_RA) - 8) & 0x7FFFF if k == "P" else pc & 0x7FFFF
        events.append(f"{round(r.time - start, 2)}:{k}{val}@{where:x}")

    def hook(x, k, reg):
        m.u.hook_add(
            UC_HOOK_CODE, record, (k, reg), begin=0x9D000000 + x, end=0x9D000000 + x
        )

    hook(int(s["writer"], 16), "P", UC_MIPS_REG_A0)
    for f, k in (("flag_ram", "F"), ("bypass", "B")):
        if not s[f]:
            continue
        for x, v in d.items():
            if v.startswith("sb ") and v.endswith(
                hex(int(s[f], 16) - 0x8170) + "($gp)"
            ):
                hook(x, k, getattr(regs, "UC_MIPS_REG_" + v.split()[1][1:-1].upper()))
    start = 0

    def step(label, ms, key=None):
        nonlocal start
        start = r.time
        events.clear()
        if key:
            if type(key) == list:
                r.press_contacts(key, 1180)
            else:
                r.press(key)
        m.changes.clear()
        r.advance(r.time + ms)
        lcd = " ".join(x.strip(" ~") for x in m.screen())
        page = next(
            (
                x
                for x in (
                    "WARRANTY",
                    "POWER_IN",
                    "XCTR_MUL",
                    "MANUAL",
                    "I_PA",
                    "Standby",
                    "ALARM",
                    "TUNE",
                    "PA OUT",
                    "RTX",
                )
                if x in lcd
            ),
            "-",
        )
        writes = " ".join(f"{addr}={v}" for _, addr, old, v in m.changes if old != v)
        if label != "boot" and not label.startswith("nav"):
            res.append(
                [
                    n,
                    case,
                    label,
                    page,
                    *bits(),
                    r.board.power_index,
                    m.pots[0],
                    " ".join(events),
                    writes,
                ]
            )

    with r.cores(False):
        step("boot", 2800)
        assert m.u.reg_read(UC_MIPS_REG_GP) & 65535 == 0x8170
        if case == "service":
            step("operate", 750, 13)
            step("operate_tune", 650, 9)
            step("enter", 1450, [12, 8])
            if "WARRANTY" in str(m.screen()):
                for k, label in zip(
                    [16, 17, 16, 17], ["right", "yes", "right2", "save"]
                ):
                    step(label, 600, k)
            step("display", 750, 12)
            step("power", 650, 11)
            step("standby", 750, 13)
            step("back", 750, 13)
            step("reenter", 1450, [12, 8])
            step("reselect", 650, 11)
        else:
            if case == "manual":
                step("nav", 430, 17)
                row = next(j for j, v in enumerate(m.screen()) if "MANUAL" in v)
                for _ in range(row - 1):
                    step("nav", 430, 16)
                step("manual", 480, 17)
            if case != "late":
                step("arm", 850, 9)
            if case == "carrier":
                from types import SimpleNamespace

                q = r.plant = SimpleNamespace(khz=7140, forward=True, drive=True)
                q.update = lambda rig: rig.board.inject(q)
                r.board.counter = True
                m.adc[:4] = [122, 41, 122, 37]
            r.setptt(1)
            step("ptt", 350)
            if case == "late":
                step("tune_keyed", 350, 9)
            step("held", 800)
            if case == "carrier":
                q.forward = q.drive = False
                m.adc[:4] = [0] * 4
            r.setptt(0)
            step("release", 1200)
            step("later", 3200)
            step("toggle", 600, 9)
    return res


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build case step screen state flag bypass level P0 events changed".split()
        )
        for rows in pool.map(
            probe,
            [
                (job, c)
                for job in jobs(Path(sys.argv[1]))
                for c in ("service", "standby", "manual", "late", "carrier")
            ],
        ):
            w.writerows(rows)
            f.flush()
