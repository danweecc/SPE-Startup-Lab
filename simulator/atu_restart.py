"""Compare original C, conditional retry and scalar inference on virtual loads."""

import csv, sys, copy, ctypes as ct
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
import numpy as np
from atu_policy import (
    RF,
    Point,
    Probe,
    Observe,
    library,
    Network,
    MatchedDetector,
    PROFILES,
    swr,
)
from atu_trials import cases, F
from atu_confirm import extra
from atu_bands import points, configurations
from scalar_fit import probes, calibrated


class Bench(RF):
    def __init__(self, f, z, noise, seed, tol):
        super().__init__(z, seed)
        self.f = f
        self.network = Network(seed if tol == 0.08 else 701, tol)
        self.det = MatchedDetector(seed, *PROFILES[noise])

    def load(self, p):
        return self.network(self.f, self.z, *p)

    def window(self, p, ms):
        a, b, c, d = super().window(p, ms)
        self.sums = a + c, b + d
        return a, b, c, d


@lru_cache(None)
def parts(f):
    # Nominal lookup, deliberately independent of the actual component errors.
    model = Network(tolerance=0)
    return (
        model,
        np.array([model.components(f, i, 0)[0] for i in range(128)])[:, None],
        np.array([model.components(f, 0, i)[1] for i in range(1024)]),
    )


def infer(b):
    f = b.f
    model, a, y = parts(f)
    l, c, _, _ = probes(f)
    states = [(0, 0), (l, 0), (l, c)]
    mags = []
    for i, j in states:
        b.window((i, j, 0), 75)
        fw, rv = b.sums
        if fw <= 0 or rv >= fw:
            return None, None
        mags.append(rv / fw)
    z = calibrated(model, f, states, mags)
    if z is None or not np.isfinite(z):
        return None, None
    candidates = []
    for side, m in enumerate((1 / (1 / (z + a) + y), a + 1 / (1 / z + y))):
        rho = np.abs((m - 50) / (m + 50))
        i, j = map(int, np.unravel_index(rho.argmin(), rho.shape))
        candidates.append((rho[i, j], i, j, side))
    _, i, j, side = min(candidates)
    b.window((i, j, side), 75)
    return Point(i, j, side, 0), z


def process(task):
    dll, key, f, z, noise, seed, tol = task
    lib = library(dll)
    lib.retry_poor.argtypes = [ct.c_int, ct.POINTER(Point), Probe, ct.POINTER(Point)]
    result = dict(
        case=key, kHz=f, seed=seed, noise=noise, tolerance=tol, R=z.real, X=z.imag
    )

    def record(b, name):
        if b.error:
            raise b.error
        result.update(
            {
                name: round(swr(b.load(b.last)), 6),
                name + "_ms": b.elapsed,
                name + "_moves": b.moves,
                name + "_code": "/".join(map(str, b.last)),
            }
        )

    def coarse(b):
        p = Point()
        if lib.tune(f, Probe(b.coarse), ct.byref(p)) <= 0:
            raise RuntimeError(key, b.error)
        if b.last != (p.l, p.c, p.side):
            b.window((p.l, p.c, p.side), 47)
        return p

    def action(b):
        n = lib.tune_actions(b.last[0], *b.sums)
        if n < 0:
            raise RuntimeError(key, b.sums)
        return n

    def finish(b, p, prefix):
        retry = action(b) == 1
        if retry:
            q = Point()
            if lib.retry_poor(f, ct.byref(p), Probe(b.coarse), ct.byref(q)) <= 0:
                raise RuntimeError(key, b.error)
            p = q
        record(b, prefix + "_before_fine")
        fine = action(b) != 0
        if fine:
            q = Point()
            if lib.refine(ct.byref(p), Observe(b.observe), 75, 900, ct.byref(q)) <= 0:
                raise RuntimeError(key, b.error)
            p = q
        if b.last != (p.l, p.c, p.side):
            raise RuntimeError(key)
        result[prefix + "_retry"] = int(retry)
        result[prefix + "_fine"] = int(fine)
        record(b, prefix)

    b = Bench(f, z, noise, seed, tol)
    fresh = copy.deepcopy(b)
    p = coarse(b)
    record(b, "coarse")
    finish(b, p, "revised")
    p, fit = infer(fresh)
    result["error_ohm"] = abs(fit - z) if fit is not None else None
    record(fresh, "direct")
    fallback = p is None or fresh.sums[0] <= 5 * fresh.sums[1]
    result["fallback"] = int(fallback)
    if fallback:
        p = coarse(fresh)
    finish(fresh, p, "scalar")
    return result


def trials(sweep):
    for k, s, z in [*cases(), *extra()]:
        yield k, F, z, "nominal", s, 0.03
    for _, f, z in points(sweep):
        for noise, seed, tol in configurations(f):
            yield f"band-{f}-{seed}", f, z, noise, seed, tol
    for k, s, z in cases():
        if k.startswith("g") and s == 701:
            for noise, seed, tol in list(configurations(F))[1:]:
                yield f"{k}-{seed}", F, z, noise, seed, tol

    from scalar_fit import cases as independent
    from sweep import Sweep

    for i, (group, f, z) in enumerate(independent(Sweep(sweep))):
        if group == "synthetic":
            yield (
                f"independent-{i}",
                f,
                z,
                "stress" if i % 2 else "nominal",
                3000 + i,
                0.08 if i % 4 < 2 else 0.03,
            )


if __name__ == "__main__":
    dll, sweep, path = map(Path, sys.argv[1:4])
    with (
        ProcessPoolExecutor(int(sys.argv[4])) as pool,
        path.open("w", newline="") as out,
    ):
        for i, row in enumerate(
            pool.map(process, [(dll, *t) for t in trials(sweep)], chunksize=4)
        ):
            if i == 0:
                w = csv.DictWriter(out, fieldnames=row)
                w.writeheader()
            w.writerow(row)
            if i % 50 == 0:
                out.flush()
