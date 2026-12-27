"""Vary first 7.1 MHz CAT response after release. Each sample uses a fresh pair."""

from switch_study import *

if __name__ == "__main__":
    builds = list(jobs(Path(sys.argv[1])))
    with ProcessPoolExecutor(4) as pool, open(sys.argv[2], "w", newline="") as out:
        w = csv.writer(out)
        w.writerow("id build inject first_rx spi5_slots first_7100 last".split())
        for row in pool.map(
            test,
            [
                (builds[i], n)
                for n in (
                    0,
                    10,
                    25,
                    40,
                    46,
                    48,
                    50,
                    60,
                    80,
                    100,
                    125,
                    150,
                    175,
                    200,
                    250,
                    300,
                    320,
                )
                for i in (7, 12)
            ],
        ):
            w.writerow(row)
            out.flush()
