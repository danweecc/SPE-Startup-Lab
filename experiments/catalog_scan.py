"""Reproduce saved CAT choices by release ID from a private library."""

import argparse
import csv
import os
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from cat_scan29 import task
from core_matrix import jobs
from hardware_cycles import write

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("library", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--start", type=int, default=0)
    args = p.parse_args()
    os.environ["SPE_FAST"] = "native"
    with (Path(__file__).resolve().parents[1] / "evidence" / ("cat-saves.csv")).open() as f:
        old = list(csv.DictReader(f))
    with ProcessPoolExecutor(5) as pool:
        tasks = []
        for side in (1, 2):
            d = args.out / str(side)
            d.mkdir(parents=True, exist_ok=True)
            for j in jobs(args.library):
                i = j[0]
                if i < args.start:
                    write(
                        d / f"{i}.csv",
                        [
                            x
                            for x in old
                            if int(x["id"]) == i and int(x["input"]) == side
                        ],
                    )
                elif not (d / f"{i}.csv").exists():
                    tasks.append(pool.submit(task, (j, d, side)))
        for result in as_completed(tasks):
            print(result.result(), flush=True)
    from cat_combine import combine

    combine([args.out / "1", args.out / "2"], args.out)
