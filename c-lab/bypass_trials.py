"""Supervised standby and interruption of offline ATU probes."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor

from ready_trials import (
    Path,
    TemporaryDirectory,
    Unified,
    VirtualPA,
    catalog,
    new_workspace,
    uart,
)


def trial(i):
    with TemporaryDirectory() as td:
        p = Path(td) / "db"
        new_workspace(p, i)
        name = catalog()[i]["name"]
        r = Unified(p, True)
        r.frequency(14060)
        r.advance(150)
        r.pa = VirtualPA(name, 8, 0.5, 25, supervised=True)
        r.pa.bridge = True

        def sample(ms):
            r.advance(ms)
            assert not r.pa.output["bias"] and not r.pa.output["watts"]
            return r.mode, r.get(1012), r.get(988), r.pa.output["through_w"]

        assert sample(70) == ("STANDBY", 2, 3, 0)
        r.p.port[5] = 0
        through = sample(70)
        assert through == ("STANDBY_TX", 2, 3, 8), (name, through)
        r.p.port[5] = 4096
        assert sample(100) == ("STANDBY", 2, 3, 0)
        uart(r, 9)
        tune = sample(40)
        assert tune == ("TUNING", 3, 3, 0), (name, tune)
        r.p.port[5] = 0
        abort = sample(20)
        assert not r.get(109) and abort[0] == "HOLD", (name, abort)
        fault = sample(150)
        assert fault == ("FAULT", 4, 3, 0), (name, fault)
        return [name, through[3], tune[0], abort[0], fault[0], r.get(130)]


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build standby_w probe keyed sustained guard".split())
        for row in pool.map(trial, range(37)):
            w.writerow(row)
            f.flush()
