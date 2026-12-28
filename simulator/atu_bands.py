"""Offline paired CPU sweep. One fresh initialization per build and band."""

import json, sys, os
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiband_atu import job_for, fixture, select_band, samples, Sweep, Checkpoint, run
from reference_tune import MatchedDetector, PROFILES, Network
from flash import catalog


def points(path):
    for band, f, z in samples(Sweep(path)):
        if f in {3610, 7032, 10106, 14050, 21010, 24896, 28318}:
            yield band, f, z


def configurations(f):
    yield "nominal", 701, 0.03
    if f == 14050:
        yield "stress", 905, 0.03
        yield "nominal", 906, 0.08


def bench(task):
    path, band, f, z, d = task
    job = job_for(path)
    r = fixture(job, cat=True, tuner=True)
    select_band(r, band, f)
    cp = Checkpoint(r)
    for noise, seed, tol in configurations(f):
        file = d / f"{job[0]}-{f}-{seed}.json"
        if file.exists():
            continue
        r = cp.restore()
        r.plant.detector = MatchedDetector(seed, *PROFILES[noise])
        r.plant.network = Network(701 if seed != 906 else seed, tol)

        class Saved:
            def restore(self):
                return r

        with r.cores(False):
            row = run(Saved(), f, z, 120000, side0="source")
        tmp = file.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(
                dict(build=job[1], noise=noise, seed=seed, tolerance=tol, **row),
                allow_nan=False,
            )
        )
        tmp.replace(file)


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    fw, sweep, d = map(Path, sys.argv[1:4])
    d.mkdir(parents=True, exist_ok=True)
    lookup = {p.name: p for p in fw.rglob("*.pk?")}
    tasks = [
        (lookup[j["name"]], b, f, z, d)
        for b, f, z in points(sweep)
        for j in catalog()
        if not all(
            (d / f"{j['id']}-{f}-{seed}.json").exists()
            for _, seed, _ in configurations(f)
        )
    ]
    print(len(tasks), flush=True)
    with ProcessPoolExecutor(int(sys.argv[4])) as pool:
        futures = {pool.submit(bench, t): t[:3] for t in tasks}
        errors = 0
        for i, x in enumerate(as_completed(futures), 1):
            if x.exception():
                errors += 1
                print(futures[x], repr(x.exception()), flush=True)
            if i % 10 == 0:
                print(i, flush=True)
        if errors:
            raise SystemExit(f"{errors} tasks failed. Resume after checking the inputs.")
