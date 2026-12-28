"""Elapsed simulated milliseconds, independent of host wall time."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from lab import IO
from peer_trials import Unified, VirtualPA, catalog, new_workspace
from run import SIM
from unicorn import UC_HOOK_MEM_WRITE


def trial(i):
    name = catalog()[i]["name"]
    with TemporaryDirectory() as td:
        path = Path(td) / "lab"
        new_workspace(path, i)
        r = Unified(path, strict=True)
        r.frequency(7100)
        r.advance(150)
        r.pa = VirtualPA(name, 8, 0.5, 25, supervised=True)
        r.peer_board()
        r.advance(50)
        times = {}

        def record(label):
            times.setdefault(label, r.time - start + 0.5)

        def write(u, op, a, size, value, user):
            if a == IO + 0x5820:
                record("P0" if value >> 8 == 17 else "P1")
            elif value >> 26 == 60 and value & 3 != prior:
                record("SPI")

        for offset in (0x5820, 0x5A20):
            r.m.u.hook_add(
                UC_HOOK_MEM_WRITE, write, begin=IO + offset, end=IO + offset + 3
            )
        send = r.m.i2c.write

        def bus(t, x):
            if len(x) >= 3 and x[0] >> 1 in (32, 33, 34) and x[1] in (18, 19):
                record("expander")
            return send(t, x)

        r.m.i2c.write = bus

        def pins():
            return [
                r.p.lines[5] & 1,
                r.p.lines.get(6, 0) & 3,
                (r.m.lines.get(0, 0) >> 6) & 1,
                (r.p.lines[1] >> 14) & 3,
                r.p.c.get(SIM + 984 * 4),
                (r.m.lines.get(5, 2) >> 1) & 1,
                (r.m.lines.get(0, 0) >> 7) & 1,
                int(r.pa.output.get("bias", False)),
                int(bool(r.pa.output.get("watts", 0))),
                int(bool(r.contacts.pending)),
            ]

        rows = []
        for label, duration in [
            ("operate", 360),
            ("power", 950),
            ("key", 80),
            ("sag", 65),
            ("release", 25),
            ("rekey", 70),
            ("unkey", 70),
            ("band", 320),
        ]:
            start = r.time
            prior = r.p.c.get(SIM + 960 * 4)
            before = pins()
            times.clear()
            if label in ("operate", "power"):
                key = 13 if label == "operate" else 11
                r.send(bytes([85, 85, 85, 1, key, key]))
            if label in ("key", "rekey"):
                r.dual_ptt(1, 1, 2)
            if label in ("release", "unkey"):
                r.dual_ptt(0, 1, 2)
            if label == "band":
                r.frequency(14050)
            if label == "sag":
                r.pa.fixed_an1 = 0
            for k in range(duration * 2):
                if label == "sag" and k == 6:
                    r.pa.fixed_an1 = None
                r.step()
                after = pins()
                for tag, a, b in zip(
                    (
                        "RF0",
                        "RG",
                        "RA6",
                        "mask",
                        "qualified",
                        "RF1",
                        "RA7",
                        "bias",
                        "watts",
                        "motion",
                    ),
                    before,
                    after,
                ):
                    if a != b:
                        times.setdefault(tag, (k + 1) / 2)
                if "qualified" in times and after[4] and k > 0:
                    times.setdefault("ready", (k + 1) / 2)
                if label == "sag" and "mask" in times:
                    assert after[3] == 3
                assert not r.p.report()["permit"] and not r.m.report()["permit"]
            if label in ("key", "rekey"):
                assert after[5] == 0 and after[7] and after[8], (name, label, after)
                assert r.mode == "TX", (name, label, r.mode, after)
            if label == "sag":
                assert (
                    r.mode == "HOLD"
                    and after[3] == 3
                    and after[4]
                    and not r.p.report()["fault"]
                ), (name, r.mode, after, times)
            if label == "band":
                assert after[3] == 3 and r.get(102) == 14050
            if label not in ("key", "rekey"):
                assert after[5] and not after[7] and not after[8], (name, label, after)
            rows.append(
                [
                    name,
                    label,
                    r.get(118),
                    r.mode,
                    *[
                        times.get(t)
                        for t in "P0 P1 SPI RG RA6 RF0 mask qualified ready expander RF1 RA7 bias watts motion".split()
                    ],
                    after[3],
                    *after[5:],
                    r.m.pots[0],
                ]
            )
        return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build stage level mode P0_ms P1_ms SPI_ms RG_ms RA6_ms RF0_ms mask_ms qualified_ms ready_ms expander_ms RF1_ms RA7_ms bias_ms watts_ms motion_ms end_mask RF1 RA7 bias watts_present pending P0".split()
        )
        for rows in pool.map(trial, range(len(catalog()))):
            w.writerows(rows)
            f.flush()
