"""Compare virtual fault reactions. Firmware-free replacement execution."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from route_compare import Unified, VirtualPA, catalog, new_workspace, uart


def trial(job):
    i, case = job
    name = catalog()[i]["name"]
    with TemporaryDirectory() as td:
        p = Path(td) / "virtual.db"
        new_workspace(p, i)
        r = Unified(p, True)
        r.load = 50 + 0j
        r.frequency(7100)
        r.advance(150)
        r.pa = VirtualPA(name, 8, 0.5, 25)
        r.pa.bridge = True
        r.advance(400)
        uart(r, 13)
        if case == "peer_high":
            r.p.port[0] &= ~16384
            if name.endswith("pk1"):
                r.supply_watch(expect_2k=True)
        r.m.port[3] = r.m.port.get(3, 0) | 512
        r.p.port[5] = 0
        r.advance(750)

        def status():
            return [
                r.mode,
                r.m.lines.get(5, 0) >> 1 & 1,
                r.p.lines.get(5, 0) & 1,
                r.m.report()["permit"],
                round(r.pa.output["watts"], 2),
                r.m.report()["fault"],
                r.p.report()["fault"],
            ]

        pre = status()
        if pre[0] != "TX":
            raise ValueError((name, case, pre))
        if case in ("drive", "swr"):
            r.forced = 1 if case == "drive" else 2
            r.apply_pins()
        elif case == "rd9":
            r.m.port[3] = r.m.port.get(3, 0) & ~512
        elif case == "peer_low":
            r.p.port[0] &= ~16384
        elif case == "peer_high":
            r.p.port[0] |= 16384
        elif case == "rail":
            r.supply_watch(failed=True)
        elapsed = {
            "peer_high": 20,
            "rail": 20,
            "rd9": 4500,
            "drive": 1800,
            "swr": 1800,
            "peer_low": 1800,
        }[case]
        transitions = [None] * 3
        for tick in range(1, 11):
            r.step()
            for j, seen in enumerate(
                (r.p.report()["fault"], r.m.report()["fault"], not r.pa.output["watts"])
            ):
                if seen and transitions[j] is None:
                    transitions[j] = tick / 2
        first = status()
        r.advance(elapsed - 5)
        hist = r.protection_history()
        return [
            name,
            case,
            *transitions,
            *pre,
            *first,
            *status(),
            *hist["interrupts"],
            hist["lost"],
        ]


if __name__ == "__main__":
    with ProcessPoolExecutor(8) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            ["build", "phase", "peer_fault_ms", "main_fault_ms", "zero_ms"]
            + [
                phase + "_" + key
                for phase in ["before", "at5", "end"]
                for key in [
                    "mode",
                    "RF1",
                    "RF0",
                    "permit",
                    "watts",
                    "fault",
                    "peer_fault",
                ]
            ]
            + ["INT3", "INT4", "lost"]
        )
        for row in pool.map(
            trial,
            [
                (i, k)
                for k in (
                    sys.argv[2:]
                    or ("drive", "swr", "rd9", "peer_low", "peer_high", "rail")
                )
                for i in range(len(catalog()))
            ],
        ):
            w.writerow(row)
            f.flush()
