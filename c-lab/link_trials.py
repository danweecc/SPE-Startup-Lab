"""Cut one side of the replacement virtual SPI pair while keyed."""

import csv
import sys
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from rail_trials import Unified, VirtualPA, catalog, new_workspace, uart
from settings import SIM


def trial(i):
    rows = []
    for side in (1, 2):
        with TemporaryDirectory() as td:
            p = Path(td) / "bench.db"
            new_workspace(p, i)
            r = Unified(p, True, strict="--strict" in sys.argv)
            name = catalog()[i]["name"]
            r.frequency(7100)
            r.advance(150)
            r.pa = pa = VirtualPA(name, 8, 0.5, 25, supervised=True)
            pa.bridge = True
            if "--board" in sys.argv or "--strict" in sys.argv:
                r.peer_board()
            r.advance(60)
            if side == 2:
                uart(r, 1)
                r.advance(160)
            uart(r, 13)
            r.advance(350)
            if "--board" in sys.argv or "--strict" in sys.argv:
                r.dual_ptt(side, 1, 2)
            else:
                r.p.port[5] = 0
            r.advance(80)
            target = r.m if side == 1 else r.p

            def take(label):
                if "--board" in sys.argv or "--strict" in sys.argv:
                    assert r.board_status()["mask"] == (side if label == "tx" else 3)
                    assert r.p.report()["fault"] == (0 if label == "tx" else 1)
                rows.append(
                    [
                        name,
                        side,
                        label,
                        r.mode,
                        r.get(41),
                        r.get(988),
                        r.p.c.get(SIM + 988 * 4),
                        pa.output["watts"],
                        r.m.report()["fault"],
                        r.p.report()["fault"],
                        r.m.report()["permit"],
                        r.p.report()["permit"],
                    ]
                )

            take("tx")
            saved = target.partner
            target.partner = SimpleNamespace(spi=deque(maxlen=1))
            r.advance(25)
            take("cut")
            target.partner = saved
            r.advance(45)
            take("restored")
    return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(7) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build side stage mode active ack mask watts cpu1 cpu2 permit1 permit2".split()
        )
        for a in pool.map(trial, range(len(catalog()))):
            w.writerows(a)
            f.flush()
