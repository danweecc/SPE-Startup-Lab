"""Offline stock pair tests. Only private in-memory EEPROM fixtures are changed."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from unicorn.mips_const import UC_MIPS_REG_GP

from calibration import profiles
from core_matrix import jobs
from rails_map import dis, fields
from rx28 import configured


def run(args):
    job, case = args
    _, n, code, _ = job
    f = fields(dis(code))
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    m.adc[5] = p.adc[0] = p.adc[8] = 75
    p.adc[1] = 500
    t = profiles()[m.spec["sha"]]["t"]
    slots = {x["field"]: x for x in t["rows"]}
    if case in ("codes", "both", "flat", "fit"):
        if not n.endswith("pk1"):
            m.ee[0x80A3:0x80A6] = bytes([160] * 3 if case == "flat" else [87, 159, 219])
    if case in ("trim", "both") and "V gain" in slots:
        m.ee[0x80DD:0x80DF] = (1100).to_bytes(2, "little")
    raw = m.ee[0x80A3:0x80A6].hex() if "P1 LOW" in slots else ""
    gain = m.ee[0x80DD:0x80DF].hex() if "V gain" in slots else ""
    rows = []
    with r.cores(False):
        r.advance(2800)
        if case == "fit":
            from pa_supply import Settings, configure
            from pa_supply import profiles as supply_profiles
            from rail_feedback import fit, reading

            info = supply_profiles()[m.spec["sha"]]
            target = (33.0, 39.0) if n.endswith("pk5") else (33.0, 39.0, 48.0)
            volts, codes = fit(target, reading(m, info))
            configure(r.board, Settings(volts, codes, rise=0, fall=0))
        gp = m.u.reg_read(UC_MIPS_REG_GP) & 65535

        def ram(a, width=2):
            return int.from_bytes(m.u.mem_read(a, width), "little")

        def field(key):
            return (
                ram(slots[key]["ram"], 2 if key == "V gain" else 1)
                if key in slots
                else None
            )

        r.press(13)
        for step in range(5):
            if case in ("vary", "settled"):
                if step == 0:
                    r.advance(r.time + 650)
                    r.press(12)
                p.adc[1] = (500, 400, 600, 300, 500)[step]
            elif step:
                r.press(11)
            r.advance(r.time + (1800 if case == "settled" else 650))
            level = r.board.power_index
            tag = next(
                ((w >> 4) & 3 for _, _, w, *_ in reversed(r.trace) if w >> 26 == 35),
                None,
            )
            adc = next(
                (w & 1023 for _, _, _, w, *_ in reversed(r.trace) if w >> 26 == 2), None
            )
            rows.append(
                [
                    n,
                    case,
                    step,
                    level,
                    tag,
                    raw,
                    *[field("P1 " + k) for k in ("LOW", "MID", "MAX")],
                    *m.pots,
                    p.lines.get(6, 0) & 3,
                    m.lines.get(0, 0) >> 6 & 1,
                    p.lines.get(5, 0) & 1,
                    gain,
                    field("V gain"),
                    p.adc[1],
                    adc,
                    ram(gp + f["v"]),
                    ram(gp + f["V"]),
                    hex(f["handler"]),
                    hex(f["vc"]),
                    hex(gp + f["V"]),
                    " ".join(" ".join(m.screen()).replace("~", " ").split())
                    if case in ("vary", "settled")
                    else m.screen()[-1].strip(),
                ]
            )
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(8) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build case step level spi23_level ee_p1 low mid max P0 P1 RG10 RA6 RF0 ee_trim gain AN1 spi02 raw voltage10 handler converter ram_V LCD".split()
        )
        for rows in pool.map(
            run,
            [
                (j, c)
                for j in jobs(Path(sys.argv[1]))
                for c in (sys.argv[3:] or ["default", "codes", "trim", "both", "flat"])
            ],
        ):
            w.writerows(rows)
            f.flush()
