"""Observe continued execution of the other processor while one reboots."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from peer_trials import Unified, VirtualPA, catalog, new_workspace
from single_reset import restart


def trial(args):
    i, cpu, case = args
    name = catalog()[i]["name"]
    with TemporaryDirectory() as td:
        path = Path(td) / "lab"
        new_workspace(path, i)
        r = Unified(path, strict=True)
        r.frequency(7140)
        r.advance(150)
        r.pa = VirtualPA(name, 8, 0.5, 25, supervised=True)
        r.pa.bridge = True
        r.peer_board()
        r.advance(60)
        r.panel_press(13)
        r.advance(390)
        r.dual_ptt(1, 1, 2)
        r.advance(80)
        assert r.mode == "TX" and r.pa.output["watts"], (name, r.mode)
        if case == "move":
            from rf_guard import Exciter

            r.suppression = Exciter()
            r.frequency(14050)
            for _ in range(250):
                r.step()
                if r.contacts.pending:
                    break
            assert r.contacts.pending, (name, r.mode)
        before = bytes(r.m.ee)
        alive = r.p if cpu == 1 else r.m
        prior = alive.report()["ms"]
        queued = len(alive.spi)
        restart(r, cpu)
        target = r.m if cpu == 1 else r.p
        # Hold just the newly reset core at its initialized entry for 25 ms.
        if case == "gap":
            step = target.step
            target.step = lambda delta: None
        first = mask = None
        high = 0
        for k in range(300):
            if case == "gap" and k == 50:
                target.spi.clear()
                target.step = step
            r.step()
            if not r.pa.output["watts"] and first is None:
                first = (k + 1) / 2
            if r.p.lines[1] >> 14 & 3 == 3 and mask is None:
                mask = (k + 1) / 2
            if first is not None:
                high = max(high, r.pa.output["watts"])
            assert not r.p.report()["permit"] and not r.m.report()["permit"]
        after = r.mode
        r.dual_ptt(0, 1, 2)
        r.advance(100)
        assert bytes(r.m.ee) == before and alive.report()["ms"] > prior
        return [
            name,
            cpu,
            case,
            queued,
            first,
            mask,
            high,
            after,
            r.mode,
            r.m.report()["fault"],
            r.p.report()["fault"],
        ]


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build cpu case queued first_zero_ms both_masked_ms resumed_peak held released fault1 fault2".split()
        )
        for row in pool.map(
            trial,
            [
                (i, c, v)
                for i in range(len(catalog()))
                for c in [1, 2]
                for v in ("tx", "gap", "move")
            ],
        ):
            w.writerow(row)
            f.flush()
