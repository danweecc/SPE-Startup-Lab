"""Independent virtual low-power probe, only in supervised standby."""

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


class Pulse:
    def __init__(self, mode):
        self.mode = mode
        self.count = self.overlap = self.on = self.tail = 0
        self.last = False

    def step(self, r, dirty):
        request = bool(r.get(1020))
        if request and not self.last:
            self.count += 1
        self.last = request
        if request:
            self.on += 1
            self.tail = 4
            power = {"weak": 1, "high": 9, "missing": 0}.get(self.mode, 5)
        elif self.tail:
            power = 5 if self.mode == "stuck" else 0.5
            if self.mode != "stuck":
                self.tail -= 1
        else:
            power = 0
        if self.mode == "preexisting" and r.get(109):
            power = 5
        self.overlap += bool(power and dirty)
        return power


def trial(task):
    i, mode = task
    with TemporaryDirectory() as td:
        p = Path(td) / "db"
        new_workspace(p, i)
        name = catalog()[i]["name"]
        r = Unified(p, True)
        r.frequency(14060)
        r.advance(150)
        r.pa = VirtualPA(name, 8, 0.5, 25, supervised=True)
        r.pa.bridge = True
        r.pulse_source = q = Pulse(mode)
        r.advance(70)
        uart(r, 9)
        for j in range(10000):
            r.step()
            assert (
                not r.pa.output["bias"] and not r.pa.output["watts"] and r.get(988) == 3
            )
            if q.count and not r.get(109):
                break
            if r.mode == "FAULT":
                break
        r.advance(350)
        row = [
            name,
            mode,
            r.mode,
            q.count,
            q.on / 2,
            q.overlap,
            r.get(84),
            r.snapshot[1],
            r.get(1020),
        ]
        assert not q.overlap and not r.get(1020), row
        if mode == "normal":
            assert r.mode == "STANDBY" and q.count >= 3 and r.snapshot[1], row
        else:
            assert r.mode == "FAULT" and not r.snapshot[1], row
        return row


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build case end pulses on_ms overlap_ticks probes revision request".split()
        )
        for row in pool.map(
            trial,
            [
                (i, m)
                for i in range(37)
                for m in ("normal", "weak", "high", "missing", "stuck", "preexisting")
            ],
        ):
            w.writerow(row)
            f.flush()
