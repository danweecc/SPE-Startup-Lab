"""Matched virtual RF plant for the host C policy. No amplifier interface."""

import copy
import ctypes as ct
import csv
from pathlib import Path
import sys
from concurrent.futures import ProcessPoolExecutor
from timed_search import Bench, Point, Probe, Observe, library
from reference_tune import MatchedDetector, Network, PROFILES
from plant import gamma, swr
from atu_trials import cases, F


class RF(Bench):
    def __init__(self, z, seed):
        self.z = z
        self.network = Network()
        self.det = MatchedDetector(seed, *PROFILES["nominal"])
        self.last = (0, 0, 1)
        self.moves = self.bits = self.elapsed = 0
        self.error = None

    def load(self, p):
        return self.network(F, self.z, *p)

    def window(self, p, ms):
        # Same 0.5 ms disturbance clock as the stock rig. Sample once per ms
        # after the C policy's 15 ms blanking interval.
        if self.last != p:
            self.moves += 1
            self.bits += sum((a ^ b).bit_count() for a, b in zip(self.last, p)) + (
                p[2] != self.last[2]
            )
        self.last = p
        self.elapsed += ms
        rho = gamma(self.load(p))
        sums = [0] * 4
        for j in range(ms):
            self.det.sample(10, rho, 0.5)
            f, r = self.det.sample(10, rho, 0.5)
            if j >= 15:
                k = 0 if j < 15 + (ms - 15) // 2 else 2
                sums[k] += f
                sums[k + 1] += r
        return sums

    def coarse(self, *args):
        try:
            return super().coarse(*args)
        except Exception as e:
            self.error = e
            return -1

    def observe(self, *args):
        try:
            return super().observe(*args)
        except Exception as e:
            self.error = e
            return -1


def simulate(task):
    dll, (key, seed, z) = task
    lib = library(dll)
    b = RF(z, seed)
    start = Point()
    n = lib.tune(F, Probe(b.coarse), ct.byref(start))
    if n <= 0:
        raise RuntimeError(key, b.error)
    winner = start.l, start.c, start.side
    if b.last != winner:
        b.window(winner, 47)

    def row(x, policy):
        return dict(
            case=key,
            policy=policy,
            swr=round(swr(x.load(x.last)), 6),
            ms=x.elapsed,
            extra=x.elapsed - b.elapsed,
            moves=x.moves,
            bits=x.bits,
            L=x.last[0],
            C=x.last[1],
            side=x.last[2],
        )

    results = [row(b, "coarse")]
    for window, budget in [
        (47, 5000),
        (75, 5000),
        (100, 5000),
        (150, 5000),
        (250, 5000),
        (0, 5000),
        (75, 450),
        (75, 900),
    ]:
        x = copy.deepcopy(b)
        out = Point()
        used = lib.refine(
            ct.byref(start), Observe(x.observe), window, budget, ct.byref(out)
        )
        if x.error:
            raise x.error
        if (
            used <= 0
            or x.last != (out.l, out.c, out.side)
            or x.elapsed - b.elapsed != used * (window or 75)
            or x.elapsed - b.elapsed > budget
        ):
            raise RuntimeError(key, window, budget, used)
        results.append(row(x, f"{window or 'adaptive'}-{budget}"))
    return results


if __name__ == "__main__":
    with (
        ProcessPoolExecutor(int(sys.argv[3])) as pool,
        Path(sys.argv[2]).open("x", newline="") as f,
    ):
        for i, rows in enumerate(
            pool.map(simulate, [(sys.argv[1], c) for c in cases()])
        ):
            if not i:
                w = csv.DictWriter(f, fieldnames=rows[0])
                w.writeheader()
            w.writerows(rows)
            f.flush()
