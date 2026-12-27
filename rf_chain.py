"""Paired stock detector and PA fault experiments. No device I/O."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from unicorn.mips_const import UC_MIPS_REG_GP

from checkpoint import Checkpoint
from core_matrix import jobs
from power_pickoff import curves
from rails_map import dis, fields
from rx28 import configured


def trial(job):
    name = job[1]
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    a = m.rf["antenna_swr"]
    meter = curves()[name]
    z = dis(job[2])
    f = fields(z)
    out = []

    def half(addr):
        return int.from_bytes(m.u.mem_read(addr, 2), "little")

    with r.cores(False):
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        r.advance(3000)
        r.press(13)
        r.advance(3850)
        r.setptt(1)
        r.advance(4300)
    gp = m.u.reg_read(UC_MIPS_REG_GP) & 65535
    saved = Checkpoint(r)
    cases = [
        ("base", 180, 8, 180, 8, 100, 0),
        ("PD1", 260, 8, 180, 8, 100, 0),
        ("PR1", 180, 36, 180, 8, 100, 0),
        ("PD2", 180, 8, 260, 8, 100, 0),
        ("PR2", 180, 8, 180, 36, 100, 0),
        ("input", 180, 8, 180, 8, 210, 0),
        ("peak", 180, 8, 180, 8, 100, 320),
        ("no_RF", 0, 0, 0, 0, 0, 0),
    ]
    if "--guards" in sys.argv:
        cases = [
            (
                k,
                0 if k.startswith("zero") else 180,
                8,
                0 if k.startswith("zero") else 180,
                8,
                100,
                0,
            )
            for k in [
                "normal",
                "Drive trip",
                "SWR trip",
                "reflected",
                "low_V",
                "high_I",
                "zero_forward_high_I",
                "zero_lowV",
                "zero_normal",
                "zero_highV",
            ]
        ]
        cases += [
            (label, 180, reverse, 180, 8, 100, 0)
            for label, reverse in [
                ("combined", 160),
                ("reverse_only", 160),
                ("zero_V_only", 8),
                ("high_V_only", 8),
            ]
        ]
    for k, pd, pr, fd, fr, drive, peak in cases:
        saved.restore()
        m.adc[:5] = [pd, pr, fd, fr, drive]
        m.adc[8] = peak
        tau = name.endswith(("pk4", "pk5"))
        p.adc[1:3] = [
            0
            if k in ("low_V", "zero_lowV", "zero_V_only")
            else 900
            if k in ("zero_highV", "high_V_only")
            else 480,
            530 if tau else 20,
        ]
        if k in ("high_I", "zero_forward_high_I", "zero_lowV", "zero_highV"):
            p.adc[2] = 800 if tau else 250
        if k == "reflected":
            m.adc[1] = 110
        if k == "combined":
            r.board.faults.add("SWR trip")
        if k.endswith("trip"):
            r.board.faults.add(k)
        start = r.time
        inhibit = None
        first = None
        duration = 4500 if "--guards" in sys.argv else 900
        with r.cores(False):
            while r.time < start + duration:
                r.step()
                if inhibit is None and m.lines.get(5, 0) & 2:
                    inhibit = r.time - start
                if (r.time - start) % 50 == 0:
                    s = " ".join(" ".join(m.screen()).replace("~", " ").split())
                    if not first and ("WARNING" in s or "ALARM" in s):
                        first = (r.time - start, s[:48])
            out.append(
                [
                    name,
                    k,
                    *m.adc[:5],
                    m.adc[8],
                    *p.adc[1:3],
                    half(gp + f["V"]),
                    half(gp + f["I"]),
                    half(a + 2),
                    half(a),
                    half(int(meter["pa_result"], 16)),
                    half(int(meter["standby_result"], 16)),
                    inhibit,
                    p.lines.get(5, 0) & 1,
                    *(first or ("", "")),
                    m.screen()[1].strip(),
                    m.screen()[-1].strip(),
                ]
            )
    return out


def fast_sites(root, path):
    from detector_audit import audit

    with open(path, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "package first_call adc_entry period_calls pairs minimum_scaled_forward".split()
        )
        w.writerows(map(audit, jobs(root)))


if __name__ == "__main__":
    if "--sites" in sys.argv:
        fast_sites(Path(sys.argv[1]), sys.argv[2])
        sys.exit()
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build case AN0 AN1 AN2 AN3 AN4 AN8 Vraw Iraw V I PA_SWR ANT_SWR average_dW peak_raw_dW RF1_ms RF0 warning_ms warning display bottom".split()
        )
        for rows in pool.map(trial, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()
