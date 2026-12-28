"""Change one virtual routing condition at a time in the seven timer variants."""

from exposure_capture import Path, ProcessPoolExecutor, csv, jobs, os, run, sys


def trial(task):
    job, variant = task
    data = run(job, variant)

    def values(phase, index):
        return " ".join(dict.fromkeys(str(x[index]) for x in data if x[2] == phase))

    return [
        job[1],
        variant,
        values("lock", -1),
        values("adjacent", -1),
        values("adjacent", 7),
        values("adjacent", 8),
        values("adjacent", 4),
    ]


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    tasks = [
        (j, v)
        for j in jobs(Path(sys.argv[1]))
        if j[0] in (2, 17, 18, 19, 28, 34, 35)
        for v in ["normal", "same", "zero", "bypass", "standby"]
    ]
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build case lock_modes adjacent_modes x20 x21 RF1".split())
        for row in pool.map(trial, tasks):
            w.writerow(row)
            f.flush()
