"""Check the firmware diagnostic with independent UART and counter samples."""

from check_conflict import (
    Unified,
    Path,
    TemporaryDirectory,
    new_workspace,
    response,
    ProcessPoolExecutor,
    csv,
    sys,
)


def trial(i):
    with TemporaryDirectory() as td:
        path = Path(td) / "radio"
        new_workspace(path, i)
        r = Unified(path, True)
        r.frequency(14100)
        r.advance(180)

        def check(cat, expected):
            r.p.rx[1].extend(response("ICOM", cat))
            r.advance(65)
            s = r.info()
            assert s["cat_khz"] == cat and s["comparison"] == expected, (
                i,
                cat,
                s["cat_khz"],
                s["measured_khz"],
                s["comparison"],
            )
            return s["frequency"]

        for d in (-5, -4, -1, 0, 1, 4, 5):
            assert (
                check(
                    14100 + d,
                    "within tolerance" if abs(d) <= 4 else "frequency mismatch",
                )
                == 14100
            )
        check(7140, "band mismatch")
        r.frequency(14500)
        check(14501, "outside supported bands")
        r.frequency(0)
        check(14099, "waiting")
        r.frequency(14100)
        r.advance(200)
        r.save_preferences(dict(r.prefs, tolerance=1))
        r = Unified(path, True)
        r.frequency(14100)
        r.advance(170)
        check(14099, "within tolerance")
        check(14098, "frequency mismatch")
        assert r.get(255) == 1
        return i, r.mult, 12, "PASS"


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f)
        w.writerow("id counter_step_khz cases result".split())
        for row in pool.map(trial, range(37)):
            w.writerow(row)
            f.flush()
