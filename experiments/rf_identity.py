"""Independent pulse and identity sweeps, disposable memory."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from calibration import inspect
from core_matrix import jobs
from fw import dis
from power_pickoff import curves
from rx28 import configured
from wiring import read


def run(task):
    job, identity = task
    i, n, b, _ = job
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    addr = 179 if n.endswith("pk1") else 156
    m.ee[addr] = identity
    z = dis(b)
    gp = 65536 + int(z[0x102C].split()[-1], 0)
    pc = int(
        next(x for x in read("acquisition-sites") if x["build"] == n)[
            "M_calls"
        ].split()[0],
        16,
    )
    slots = [
        gp + int(z[k].split(", ")[1].split("(")[0], 0)
        for k in range(pc, pc + 510, 4)
        if z.get(k, "").startswith("sh ") and "($gp)" in z[k]
    ]
    assert len(slots) == 9

    def half(a):
        return int.from_bytes(m.u.mem_read(a, 2), "little")

    meter = curves()[n]
    a = m.rf["antenna_swr"]
    rows = []
    with r.cores(False):
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        r.advance(3000)
        if "Standby" not in "".join(m.screen()):
            return [
                [
                    n,
                    identity,
                    "unconfirmed",
                    *([""] * 15),
                    " ".join(" ".join(m.screen()).replace("~", " ").split())[:110],
                ]
            ]
        cal = inspect(m.spec["sha"], m.ee, bytes(m.u.mem_read(0, 8192)))
        fields = " ".join(
            f"{x['field'].replace(' ', '_')}={x['live']}"
            for x in cal["rows"]
            if x["field"] in ("V gain", "I gain", "I offset", meter["rf"])
        )
        for mode in (
            ["standby", "operate", "AN8_zero", "pulse_AN4", "pulse_AN0", "pulse"]
            if "--isolate" in sys.argv
            else ["standby", "operate", "pulse", "pulse_AN0", "pulse_AN4", "AN8_zero"]
            if "--hold" in sys.argv
            else ["standby", "operate", "pulse"]
        ):
            if mode == "operate":
                r.setptt(0)
                r.advance(r.time + 500)
                r.press(13)
                r.advance(r.time + 800)
            r.setptt(1)
            m.adc[:5] = [180, 36, 240, 48, 100]
            m.adc[8] = 0 if mode == "AN8_zero" else 320
            for j in range(120):
                if mode in ("pulse", "pulse_AN0"):
                    m.adc[0] = 260 if j % 2 else 100
                if mode in ("pulse", "pulse_AN4"):
                    m.adc[4] = 150 if j % 2 else 50
                r.advance(r.time + 8)
            rows.append(
                [
                    n,
                    identity,
                    mode,
                    fields,
                    m.c.get(m.rf["op"]) & 255,
                    half(a + 2),
                    half(a),
                    half(int(meter["pa_result"], 16)),
                    half(int(meter["standby_result"], 16)),
                    *(half(k) for k in slots),
                    m.screen()[1].strip(),
                ]
            )
    return rows


def tasks(root):
    matrix = read("../evidence/hardware-matrix")
    for j in jobs(root):
        codes = {
            int(x["code"])
            for x in matrix
            if x["file"] == j[1] and x["status"] == "Standby"
        }
        if not codes:
            codes = {
                31: {15, 25},
                32: {15, 25},
                33: {15, 25},
                34: {61, 62},
                35: {61, 62},
                36: {42, 44, 46},
            }[j[0]]
        for code in sorted(codes):
            yield j, code
            if "--isolate" in sys.argv or "--hold" in sys.argv:
                break


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build identity mode calibration op PA_SWR ANT_SWR average_dW peak_raw_dW slot1 slot2 slot3 slot4 slot5 slot6 slot7 slot8 slot9 LCD".split()
        )
        for rows in pool.map(run, tasks(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()
