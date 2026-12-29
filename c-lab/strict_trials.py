"""Offline strict peer. Compare external gates and supply selectors to stock traces."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from peer_trials import Unified, VirtualPA, catalog, new_workspace, uart
from run import SIM
from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE


def trial(i):
    panel = "--matrix" in sys.argv
    name = catalog()[i]["name"]
    large = name.endswith("pk1")
    with TemporaryDirectory() as td:
        path = Path(td) / "lab"
        new_workspace(path, i)
        r = Unified(path, True, strict=True)
        initial = bytes(r.m.ee)

        def guard(u, op, a, size, val, data):
            raise AssertionError(f"CPU1 used injected data at {a:x}")

        r.m.u.hook_add(
            UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE,
            guard,
            begin=SIM + 112 * 4,
            end=SIM + 114 * 4 - 1,
        )
        r.m.u.hook_add(
            UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE, guard, begin=SIM + 200, end=SIM + 203
        )
        if panel:
            r.m.u.hook_add(
                UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE, guard, begin=SIM + 8, end=SIM + 11
            )
            r.frequency(7100)
            r.advance(150)
            assert r.mode == "STANDBY", (name, r.mode)
            r.m.panel_contacts = [(1, 4), (2, 3)]
            r.advance(14)
            r.m.panel_contacts = ()
            r.advance(14)
            assert r.mode == "STANDBY"
        counts = []
        for khz in (1900, 7100, 14050, 14051, 28500, 50500, 0, 7100):
            r.frequency(khz)
            r.advance(50)
            t, ms, edges = r.divider.windows[-1]
            assert ms == 8 / r.mult, (name, ms, r.mult)
            assert edges == (khz + r.mult // 2) // r.mult, (name, khz, edges)
            assert r.get(102) == edges * r.mult, (name, khz, edges, r.get(102))
            counts.append(r.get(102))
        r.pa = VirtualPA(name, 8, 0.5, 25, supervised=True)
        r.pa.bridge = True
        r.peer_board()
        r.advance(60)
        if panel:
            r.panel_press(13)
        else:
            uart(r, 13)
        src = (
            Path(__file__).resolve().parents[1] / "hardware/power-study/power-path.csv"
        )
        with src.open() as f:
            stock = {
                int(v["level"]): v
                for v in csv.DictReader(f)
                if v["build"] == name and v["case"] == "default"
            }
        rows = []
        for j in range(2 if name.endswith("pk5") else 3):
            if j:
                if panel:
                    r.panel_press(11)
                else:
                    uart(r, 11)
            r.advance(370)
            for _ in range(17):
                if r.p.c.get(SIM + 984 * 4) == r.get(118) + 1:
                    break
                r.advance(50)
            level = r.get(118)
            b = stock[level]
            assert r.m.pots[0] == int(b["P0"]), (
                name,
                level,
                r.m.pots,
                b["P0"],
                r.m.adc[5],
            )
            p1 = r.m.pots[1]
            assert r.pa.output["target_v"] == r.pa.rails[level]
            assert (r.p.lines[5] & 1) == int(large)
            assert r.m.pots[0] is not None and r.m.pot_pending is None
            assert r.m.lines[6] & 4096
            rg = r.p.lines.get(6, 0) & 3
            ra6 = (r.m.lines.get(0, 0) >> 6) & 1
            assert r.mode == "OPERATE" and r.p.c.get(SIM + 984 * 4) == level + 1, (
                name,
                level,
                r.mode,
                r.p.report(),
            )
            assert p1 == (None if large else int(b["P1"])), (name, level, p1, b)
            assert rg == int(b["RG10"]), (name, level, rg, b)
            if name.endswith("pk4"):
                assert ra6 == int(b["RA6"])
            assert min(r.p.capture_reads[:4]) > 0
            assert not r.p.report()["permit"] and not r.m.report()["permit"]
            assert not r.p.changes and bytes(r.m.ee) == initial
            assert all(
                k in r.p.private_writes or not r.p.c.get(SIM + k * 4)
                for k in range(1024)
            )
            rows.append(
                [
                    name,
                    level,
                    ms,
                    r.mult,
                    *counts,
                    p1,
                    rg,
                    ra6,
                    min(r.p.capture_reads[:4]),
                    r.p.c.get(SIM + 980 * 4),
                    r.m.pots[0],
                    b["P0"],
                    r.p.lines[5] & 1,
                    r.pa.output["target_v"],
                ]
            )
        assert len({row[1] for row in rows}) == len(rows)
        return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build level gate_ms multiplier k1900 k7100 k14050 k14051 k28500 k50500 loss return P1 RG10 RA6 min_capture_reads feedback_dV P0_command P0_stock RF0 target_V".split()
        )
        for rows in pool.map(trial, range(len(catalog()))):
            w.writerows(rows)
            f.flush()
