"""Trace holds under repeated CAT reports without PTT."""

import pair_diff as replay
from pathlib import Path
import sys, csv
from concurrent.futures import ProcessPoolExecutor

seq = [
    7100,
    7099,
    7100,
    7101,
    7100,
    14060,
    14052,
    14050,
    14049,
    14047,
    14041,
    14040,
    14039,
    14050,
    14051,
    14058,
    14059,
    14060,
]


def probe(job):
    replay.events = [(str(f), f, 320) for f in seq]
    return [
        job[0],
        job[1] if len(job) > 1 else "replacement",
        *[x["relays"]["L"] for x in replay.run(job)],
    ]


if __name__ == "__main__":
    with ProcessPoolExecutor(10) as pool, open(sys.argv[2], "w", newline="") as out:
        w = csv.writer(out)
        w.writerow(
            ["id", "source", *[str(i) + "_" + str(f) for i, f in enumerate(seq)]]
        )
        tasks = list(replay.jobs(Path(sys.argv[1])))
        for row in pool.map(probe, tasks + [(j[0],) for j in tasks]):
            w.writerow(row)
            out.flush()
