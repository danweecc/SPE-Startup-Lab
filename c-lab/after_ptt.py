"""CAT response phase vs PTT-release experiment on original pairs."""

from switch_study import *


def run(t):
    j, k, extra = t
    return release(j, k, extra) + [extra]


if __name__ == "__main__":
    builds = list(jobs(Path(sys.argv[1])))
    trials = [(j, 50, 0) for j in builds]
    trials += [
        (builds[7], k, extra)
        for extra in (0, 32, 64, 96, 128, -220)
        for k in (10, 40, 41, 42, 43, 44, 45, 46, 60, 180)
    ]
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as out:
        w = csv.writer(out)
        w.writerow(
            "id build inject first_rx spi5_slots first_7100 last extra_ptt".split()
        )
        for row in pool.map(run, trials):
            w.writerow(row)
            out.flush()
