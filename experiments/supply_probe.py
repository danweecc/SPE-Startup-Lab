"""Original applications in a virtual rig only. Perturb peer inputs, log actual edges."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from unicorn import UC_HOOK_MEM_WRITE

from core_matrix import jobs
from io_survey import apply
from lab import BASE, IO, PC
from rx28 import configured


def run(job):
    r = configured(job, tuner=True)
    m, p = r.m, r.p
    out = []
    events = []
    states = {}

    def watch(c, port, mask, label):
        addr = IO + 0x86020 + 64 * port
        states[label] = 0

        def store(u, op, a, size, v, _):
            prev = states[label]
            now = apply(prev, a - addr, v) & mask
            if now != prev:
                states[label] = now
                events.append(
                    f"{r.time - start}:{label}={now >> (mask & -mask).bit_length() - 1}@{u.reg_read(PC) - BASE:X}"
                )

        c.u.hook_add(UC_HOOK_MEM_WRITE, store, begin=addr, end=addr + 15)

    watch(p, 5, 1, "RF0")
    watch(p, 6, 3, "RG")
    watch(m, 5, 2, "RF1")
    watch(m, 0, 128, "RA7")
    start = 0

    def phase(stage, ms, code=None, level=0, key=None):
        nonlocal start
        start = r.time
        events.clear()
        if key:
            r.press(key, hold=125)
        while r.time < start + ms:
            r.step()
            if code is not None and p.spi and p.spi[0] >> 26 == 35:
                p.spi[0] = (p.spi[0] & ~240) | (code << 6) | (level << 4)
        feedback = [
            (t - start, w & 1023, w >> 16 & 1023)
            for _, t, a, w, *_ in r.trace
            if t > start and w >> 26 == 2
        ]
        commands = [
            (a >> 4) & 15 for _, t, a, w, *_ in r.trace if t > start and a >> 26 == 35
        ]
        match = next((t for t, v, i in feedback if (v, i) == tuple(p.adc[1:3])), None)
        out.append(
            [
                job[1],
                stage,
                commands[-1] if commands else None,
                code,
                level if code != None else None,
                p.lines.get(5, 0) & 1,
                p.lines.get(6, 0) & 3,
                m.lines.get(5, 0) >> 1 & 1,
                m.lines.get(0, 0) >> 7 & 1,
                m.pots[1],
                *p.adc[1:3],
                len(feedback),
                match,
                *(feedback[-1][1:] if feedback else [None, None]),
                " ".join(events),
            ]
        )

    if "--tune" in sys.argv:
        from contextlib import nullcontext

        from checkpoint import Checkpoint
        from paired_atu import run as search
        from timeline import apply as load

        with nullcontext():
            phase("boot", 2200)
            if "Standby" not in "".join(m.screen()):
                phase("warmup", 9600)
            load(r, "load", [[1000, 0, 0], [60000, 0, 0]], 7140, 10)
            snap = Checkpoint(r)
            start = r.time
            events.clear()
            result = search(snap, 7140, complex(65, 15), limit=5000)
            row = [
                job[1],
                result["order"],
                result["outcome"],
                result["transitions"],
                " ".join(events),
            ]
            snap.restore()
            states.update(
                RF0=p.lines.get(5, 0) & 1,
                RF1=m.lines.get(5, 0) & 2,
                RA7=m.lines.get(0, 0) & 128,
                RG=p.lines.get(6, 0) & 3,
            )
            phase("operate", 1000, key=13)
            events.clear()
            start = r.time
            r.press(10)
            r.advance(start + 2600)
            return [
                [
                    *row,
                    int(r.board.live),
                    p.lines.get(5, 0) & 1,
                    m.lines.get(5, 0) >> 1 & 1,
                    m.lines.get(0, 0) >> 7 & 1,
                    " ".join(events),
                ]
            ]
    if "--off" in sys.argv:
        if "--released" in sys.argv:
            r.board.mode(True)
        with r.cores(False):
            phase("boot", 2200)
            if "Standby" not in "".join(m.screen()):
                phase("warmup", 9600)
            phase("idle", 600)
            phase("operate", 1000, key=13)
            initial = p.lines.get(5, 0) & 1
            events.clear()
            start = r.time
            r.press(10)
            r.advance(start + 5500)
            return [
                [
                    job[1],
                    initial,
                    p.lines.get(5, 0) & 1,
                    m.lines.get(5, 0) >> 1 & 1,
                    m.lines.get(0, 0) >> 7 & 1,
                    int(r.board.live),
                    " ".join(events),
                    " ".join(" ".join(m.screen()).split())[:45],
                ]
            ]
    if "--paths" in sys.argv:
        from unicorn.mips_const import UC_MIPS_REG_GP

        from rails_map import dis, fields

        z = dis(job[2])
        f = fields(z)

        def capture(tag):
            gp = m.u.reg_read(UC_MIPS_REG_GP) & 65535
            vi = [int.from_bytes(m.u.mem_read(gp + f[k], 2), "little") for k in "viVI"]
            load = z[f["vc"] + 28]
            gain = 1000
            if load.startswith("lhu "):
                address = gp + int(load.split(", ")[1].split("(")[0], 0)
                gain = int.from_bytes(m.u.mem_read(address, 2), "little")
            records.append(
                [
                    job[1],
                    gain,
                    tag,
                    hex(f["handler"]),
                    hex(f["vc"]),
                    hex(f["ic"]),
                    *vi,
                    *out[-1][5:10],
                    out[-1][-1],
                    " ".join(" ".join(m.screen()).split())[:62],
                ]
            )

        records = []
        with r.cores(False):
            phase("boot", 2200)
            if "Standby" not in "".join(m.screen()):
                phase("warmup", 9600)
            m.adc[5] = p.adc[0] = p.adc[8] = 75
            phase("operate", 1000, key=13)
            r.setptt(1)
            phase("ptt", 500)
            for v, i in [(220, 33), (480, 22), (625, 15), (950, 7), (0, 0)]:
                p.adc[1:3] = [v, i]
                phase(f"adc{v}", 600)
                capture(f"adc{v}")
            r.setptt(0)
            phase("release", 600)
            phase("tune", 900, key=9)
            capture("tune")
            r.setptt(1)
            m.adc[:5] = [180, 8, 180, 8, 100]
            phase("keyed", 1300)
            capture("keyed")
            r.setptt(0)
            m.adc[:5] = [0] * 5
            phase("loss", 1500)
            capture("loss")
            phase("off", 1800, key=10)
            capture("off")
        return records
    with r.cores(False):
        phase("boot", 2200)
        if "Standby" not in "".join(m.screen()):
            phase("warmup", 9600)
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        phase("idle", 600)
        phase("operate", 1000, key=13)
        r.setptt(1)
        phase("ptt", 500)
        for v, i in [(220, 33), (480, 22), (625, 15), (950, 7), (0, 0)]:
            p.adc[1:3] = [v, i]
            phase(f"adc{v}", 600)
        r.setptt(0)
        phase("release", 600)
        phase("standby", 900, key=13)
        for code in [0, 1, 2, 3]:
            for level in [0, 1, 2, 3]:
                phase(f"field{code}_{level}", 450, code, level)
        phase("reset_field", 500, 0)
        phase("alt_rx", 600, 3, 1)
        r.setptt(1)
        phase("alt_tx", 500, 3, 1)
        r.setptt(0)
        phase("alt_end", 700, 3, 1)
        phase("normal_off", 500, 0, 1)
        phase("operate2", 900, key=13)
        r.setptt(1)
        phase("tx2", 500)
        r.board.faults.add("Drive trip")
        phase("trip", 1800)
        r.setptt(0)
        r.board.faults.clear()
        phase("unkey", 600)
    return out


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        if "--tune" in sys.argv:
            w.writerow(
                "build order outcome transitions tune_edges live RF0 RF1 RA7 off_edges".split()
            )
        elif "--off" in sys.argv:
            w.writerow("build initial_RF0 RF0 RF1 RA7 live edges display".split())
        elif "--paths" in sys.argv:
            w.writerow(
                "build gain stage handler voltage_fn current_fn raw1 raw2 V I RF0 RG10 RF1 RA7 P1 edges display".split()
            )
        else:
            w.writerow(
                "build stage sent_nibble forced_76 forced_54 RF0 RG10 RF1 RA7 P1 AN1 AN2 packets match_ms feedback1 feedback2 edges_ms_pin_value_offset".split()
            )
        for rows in pool.map(run, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()
            print(rows[0][0], flush=True)
