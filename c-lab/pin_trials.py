"""Offline selector faults while virtual PTT is held. Never connects to a device."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from peer_trials import Unified, VirtualPA, catalog, new_workspace, uart
from run import SIM


def trial(args):
    i, case = args
    name = catalog()[i]["name"]
    two = name.endswith("pk1")
    with TemporaryDirectory() as td:
        path = Path(td) / "lab"
        new_workspace(path, i)
        r = Unified(path, strict=True)
        baseline = bytes(r.m.ee)
        r.frequency(7100)
        r.advance(150)
        r.pa = VirtualPA(name, 8, 0.5, 25, supervised=True)
        r.peer_board()
        r.advance(50)
        off = r.p.lines[5] & 1
        assert off == int(not two) and not r.pa.output["target_v"]
        uart(r, 13)
        r.advance(380)
        r.dual_ptt(1, 1, 2)
        r.advance(75)
        assert r.mode == "TX" and r.pa.output["watts"] > 0, (name, r.mode, r.pa.output)
        supply = r.pa.selector
        cmd = r.get(118) + 1
        target = r.pa.output["target_v"]
        assert target == r.pa.rails[cmd - 1]
        # Independently corrupt the request mirror for one plant tick. The
        # selected voltage must still be determined by the electrical inputs.
        r.p.c.put(SIM + 960 * 4, 0)
        r.step()
        assert r.pa.output["target_v"] == target
        r.p.c.put(SIM + 960 * 4, cmd)
        if case == "enable":
            supply.force["rf0"] = off
        elif case == "selector":
            if two:
                supply.force["rg"] = 0 if cmd != 3 else 3
            else:
                supply.force["p1"] = supply.codes[-1 if cmd != 3 else 0]
        elif case == "aux":
            supply.force["ra6"] = 1 - ((r.m.lines.get(0, 0) >> 6) & 1)
        elif case == "unused":
            supply.force["rg"] = 2
        first = trip = None
        for k in range(600):
            r.step()
            if k == 0:
                wrong = r.pa.output["target_v"]
                assert (wrong == target) == (case == "aux")
            assert not r.p.report()["permit"] and not r.m.report()["permit"]
            if r.board_status()["mask"] == 3:
                if first is None:
                    first = (k + 1) / 2
            else:
                assert first is None
            if r.mode == "FAULT":
                trip = (k + 1) / 2
                break
        if case == "aux":
            assert r.pa.output["ra6_mismatch"] and trip is None and r.mode == "TX"
        else:
            assert first and trip and r.p.c.get(SIM + 976 * 4) in (2, 3), (
                name,
                case,
                first,
                trip,
                r.pa.output,
            )
            supply.force.clear()
            r.advance(30)
            assert (
                r.mode == "FAULT"
                and r.p.lines[5] & 1 == off
                and r.pa.output["watts"] == 0
            )
        assert bytes(r.m.ee) == baseline
        return [
            name,
            case,
            cmd,
            target,
            wrong,
            first,
            trip,
            r.pa.output["rail_fault"],
            r.mode,
        ]


if __name__ == "__main__":
    tasks = [
        (i, c)
        for i, s in enumerate(catalog())
        for c in ["enable", "selector"]
        + {"1": ["unused"], "4": ["aux"]}.get(s["name"][-1], [])
    ]
    with ProcessPoolExecutor(6) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build case command initial_V injected_V inhibited_ms fault_ms rail_fault mode".split()
        )
        for row in pool.map(trial, tasks):
            w.writerow(row)
            f.flush()
