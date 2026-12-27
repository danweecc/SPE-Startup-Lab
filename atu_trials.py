"""Offline Taurus CPU pair replay worker. Use a fresh virtual state per case."""

import cmath
import hashlib
import os
from pathlib import Path

from multiband_atu import Checkpoint, fixture, job_for, run, select_band
from reference_tune import MatchedDetector, Network, PROFILES
from search_builds import Z

F = 14050


def cases():
    for seed in range(701, 901):
        yield f"tr-{seed}", seed, Z
    for radius in (0.15, 0.30, 0.45, 0.55, 0.62):
        for angle in range(-180, 180, 15):
            g = cmath.rect(radius, cmath.pi * angle / 180)
            z = 50 * (1 + g) / (1 - g)
            for seed in (701, 702):
                yield f"g{round(100 * radius)}_{angle}_{seed}", seed, z


def initialize(package):
    global saved
    os.environ["SPE_FAST"] = "native"
    job = job_for(Path(package))
    if job[0] != 6:
        raise ValueError("requires 08_06_26_A_T.pk4")
    r = fixture(job, cat=True, tuner=True)
    select_band(r, 4, F)
    saved = Checkpoint(r)


def stock(case):
    key, seed, z = case
    r = saved.restore()
    r.plant.detector = MatchedDetector(seed, *PROFILES["nominal"])
    r.plant.network = Network()
    path = []

    def trace(r, ms, state, bus):
        if r.plant.forward and (not path or path[-1] != bus):
            path.append(bus)

    class Current:
        def restore(self):
            return r

    with r.cores(False):
        row = run(Current(), F, z, 120000, side0="source", trace=trace)
    digest = hashlib.sha256(str(path).encode()).hexdigest()
    if (
        key == "tr-701"
        and digest != "73133e6c5b66e8aebb1a78c00250b4eec6c2a7115d1477cc1fbdf7ce81cb864f"
    ):
        raise RuntimeError((digest, row))
    return dict(case=key, seed=seed, ordered_path=digest, **row)
