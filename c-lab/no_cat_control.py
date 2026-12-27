"""Recheck the four CAT exceptions using the original no-CAT counter fixture."""

from bias_probe import replay, lines, jobs, Path, ProcessPoolExecutor, sys
import csv


def run(job):
    def obs(r, f, t):
        if t == "end":
            return dict(band=r.m.c.get(r.m.rf["band"]) & 255, slot=lines(r)[6] & 127)

    phases = replay((job, "control"), obs)["phases"]
    return [*job[:2], *[p[k] for p in phases[1:4] for k in ("band", "slot")]]


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "id build band14060 slot14060 band7140 slot7140 band7160 slot7160".split()
        )
        for row in pool.map(
            run, [j for j in jobs(Path(sys.argv[1])) if j[0] in (0, 7, 15, 22, 23)]
        ):
            w.writerow(row)
