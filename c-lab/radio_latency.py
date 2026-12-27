"""Offline latency budgets. No CAT transmission or physical interfaces."""

import csv
import sys
from math import ceil

from pulse_trials import (
    Path,
    ProcessPoolExecutor,
    TemporaryDirectory,
    Unified,
    VirtualPA,
    catalog,
    new_workspace,
    uart,
)


class Link:
    def __init__(self, start, stop, power, drop):
        self.start = start
        self.stop = stop
        self.power = power
        self.drop = drop
        self.last = False
        self.ticks = self.radiating = self.overlap = self.pulses = 0

    def step(self, r, dirty):
        request = bool(r.get(1020))
        if request != self.last:
            self.ticks = 0
            self.last = request
        self.ticks += 1
        if request:
            active = self.ticks > self.start * 2 and not (
                self.drop and self.ticks > (self.start + 20) * 2
            )
            if active and self.ticks == self.start * 2 + 1:
                self.pulses += 1
        else:
            active = self.radiating and self.ticks <= self.stop * 2
        self.radiating = self.power if active else 0
        self.overlap += bool(dirty and self.radiating)
        return self.radiating


def trial(task):
    radio, baud, start, stop, case = task
    with TemporaryDirectory() as td:
        p = Path(td) / "db"
        new_workspace(p, 7)
        r = Unified(p, True)
        r.frequency(14050)
        r.load = complex(82.8145, 27.4115)
        r.advance(180)
        r.pa = VirtualPA(catalog()[7]["name"], 8, 0.5, 25, supervised=True)
        r.pa.bridge = True
        r.pulse_source = q = Link(
            start, stop, 10 if case == "10W" else 5, case == "loss"
        )
        r.advance(80)
        t = r.time
        uart(r, 9)
        for j in range(7000):
            r.step()
            assert (
                not r.pa.output["bias"] and not r.pa.output["watts"] and r.get(988) == 3
            )
            if j > 40 and not r.get(109):
                break
        elapsed = r.time - t
        end = r.mode
        r.advance(350)
        ok = case == "nominal"
        row = [
            radio,
            baud,
            case,
            start,
            stop,
            end,
            elapsed,
            q.pulses,
            q.overlap,
            r.snapshot[1],
        ]
        assert (
            (end == "STANDBY" if ok else end == "FAULT")
            and bool(r.snapshot[1]) == ok
            and not q.overlap
            and not r.get(1020)
        ), row
        return row


def tasks():
    for radio, on, off in [
        ("TS-590SG", 4, 3),
        ("IC-7300", 8, 8),
        ("FTDX10", 4, 4),
        ("Flex-host", 0, 0),
    ]:
        for baud in [9600, 38400] if on else [0]:

            def ms(n):
                return ceil(n * 10000 / baud) + 8 if baud else 15

            for case in ("nominal", "10W", "loss", "late", "stuck"):
                yield (
                    radio,
                    baud,
                    80 if case == "late" else ms(on),
                    130 if case == "stuck" else ms(off),
                    case,
                )


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "budget baud case start_ms stop_ms end elapsed_ms pulses overlap revision".split()
        )
        for row in pool.map(trial, tasks()):
            w.writerow(row)
            f.flush()
