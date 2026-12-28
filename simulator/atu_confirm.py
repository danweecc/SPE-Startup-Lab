"""Hold-out replay of seven deliberately selected Smith chart points."""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json, sys, os
from atu_trials import cases, initialize, stock
from atu_policy import simulate


def extra():
    for key, _, z in cases():
        if key in {
            "g55_45_701",
            "g62_45_701",
            "g62_105_701",
            "g62_165_701",
            "g30_30_701",
            "g62_135_701",
            "g55_90_701",
        }:
            for seed in range(1201, 1221):
                yield key[:-3] + str(seed), seed, z


def paired(task):
    case, dll = task
    return dict(stock=stock(case), policies=simulate((dll, case)))


if __name__ == "__main__":
    package, dll, directory = map(Path, sys.argv[1:4])
    directory.mkdir(exist_ok=True, parents=True)
    with ProcessPoolExecutor(
        int(sys.argv[4]), initializer=initialize, initargs=(package,)
    ) as pool:
        tasks = [
            (c, dll) for c in extra() if not (directory / (c[0] + ".json")).exists()
        ]
        for n, r in enumerate(pool.map(paired, tasks)):
            p = directory / (r["stock"]["case"] + ".json")
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps(r, allow_nan=False))
            os.replace(tmp, p)
            if n % 10 == 9:
                print(n + 1, flush=True)
