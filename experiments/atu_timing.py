"""Replay the measured TR0003 Taurus case and check every relay command."""

import argparse
import csv
import os
from pathlib import Path
from statistics import median
from time import perf_counter


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("package", type=Path)
    p.add_argument("--repeats", type=int, default=3)
    p.add_argument(
        "--sensitivity",
        action="store_true",
        help="also isolate detector and network effects, then vary detector seed",
    )
    args = p.parse_args()
    if args.package.name != "08_06_26_A_T.pk4" or args.repeats < 1:
        p.error("expected 08_06_26_A_T.pk4 and at least one run")
    os.environ["SPE_FAST"] = "native"
    from taurus_compare import trial

    with (Path(__file__).resolve().parents[1] / "evidence" / ("taurus-14050.csv")).open() as f:
        refs = {
            r["model"]: r
            for r in csv.DictReader(f)
            if r["package"] == args.package.name and r["side0"] == "source"
        }
    for model in ("ideal", "nominal"):
        ref = refs[model]
        times = []
        for i in range(args.repeats):
            start = perf_counter()
            row, _ = trial((args.package, model, "source"))
            times.append(perf_counter() - start)
            for key in (
                "transitions",
                "stop_ms",
                "ordered_path",
                "final_SWR",
                "exit_state",
                "ee_writes",
                "changed_offsets",
            ):
                if str(row[key]) != ref[key]:
                    raise RuntimeError((model, key, row[key], ref[key]))
            print(
                model,
                i,
                times[-1],
                row["transitions"],
                row["stop_ms"],
                row["final_SWR"],
                row["ordered_path"],
                flush=True,
            )
        print(model, "median seconds including setup", median(times))

    if args.sensitivity:
        sensitivity(args.package)


def sensitivity(path):
    from reference_tune import PROFILES, MatchedDetector, Network
    from taurus_compare import trial

    cases = [("detector", 701), ("network", 701), ("quiet", 701)]
    cases.extend(("nominal", seed) for seed in range(702, 706))
    for name, seed in cases:

        def setup(plant, case, seed=seed):
            if case != "detector":
                plant.network = Network()
            if case != "network":
                profile = "quiet" if case == "quiet" else "nominal"
                plant.detector = MatchedDetector(seed, *PROFILES[profile])

        row, _ = trial((path, name, "source"), setup=setup)
        print(name, seed, row, flush=True)


if __name__ == "__main__":
    main()
