"""Observe P0 changes from matrix keys in the compiled strict pair."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from peer_trials import Unified, catalog, new_workspace


def trial(i):
    name = catalog()[i]["name"]
    with TemporaryDirectory() as td:
        path = Path(td) / "lab"
        new_workspace(path, i)
        r = Unified(path, True, strict=True)
        for level, value in enumerate((61, 109, 177)):
            r.m.ee[0x8061 + level * (10 if name.endswith("pk1") else 11)] = value
        ee = bytes(r.m.ee)
        r.frequency(7140)
        r.advance(190)
        original, psu = r.m.pots
        rows = []

        def snap():
            rows.extend((r.mode, r.get(116), *r.m.pots))

        snap()
        r.panel_press(6)
        r.advance(90)
        snap()
        r.panel_press(12)
        r.advance(180)
        snap()
        r.panel_press(9)
        snap()
        r.carrier = False
        r.advance(170)
        snap()
        assert (
            bytes(r.m.ee) == ee
            and not r.m.report()["permit"]
            and not r.p.report()["permit"]
        )
        return [name, *rows]


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            ["build"]
            + [
                phase + "_" + k
                for phase in ("initial", "manual", "exit", "tune", "cancel")
                for k in ("mode", "edit", "P0", "P1")
            ]
        )
        for row in pool.map(trial, range(37)):
            w.writerow(row)
            f.flush()
