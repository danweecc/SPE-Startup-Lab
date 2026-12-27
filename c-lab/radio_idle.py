"""First clear of the reported frequency after one reply, in 10 ms bins."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from settings import catalog

from radio_matrix import Receiver, choices, frame, jobs


def idle(job):
    out = []
    seen = set()
    for row in choices(job[0]):
        name = row["radio"]
        if (
            name in seen
            or row["bit7"] == "1"
            or row["model_code"] == "14"
            or not frame(row, 14050)
        ):
            continue
        if "--all" not in sys.argv and name != "ICOM":
            continue
        seen.add(name)
        r = Receiver(job, "--guest" not in sys.argv, row)
        r.advance(1300)
        first = r.advance(350, frame(row, 14050))
        clear = None
        for ms in range(360, 5510, 10):
            if not r.advance(10):
                clear = ms
                break
        out.append(
            [job[0], name, row["model_code"], first, clear]
            if "--all" in sys.argv
            else [job[0], first, clear]
        )
    return out


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(5) as pool:
        w = csv.writer(sys.stdout, lineterminator="\n")
        w.writerow(
            [
                "id",
                *(["radio", "model_code"] if "--all" in sys.argv else []),
                "initial_khz",
                "clear_ms",
            ]
        )
        for rows in pool.map(
            idle,
            [(i,) for i in range(len(catalog()))]
            if "--guest" in sys.argv
            else jobs(Path(sys.argv[1])),
        ):
            w.writerows(rows)
            sys.stdout.flush()
