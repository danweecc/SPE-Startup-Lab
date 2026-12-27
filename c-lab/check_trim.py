"""Sweep signed counter trim in the replacement guest, then verify persistence."""

from check_conflict import (
    Unified,
    Path,
    TemporaryDirectory,
    new_workspace,
    transaction,
    response,
    ProcessPoolExecutor,
    csv,
    sys,
)
import preferences


def trial(i):
    with TemporaryDirectory() as td:
        path = Path(td) / "station"
        new_workspace(path, i)
        initial = transaction(path)[:3]
        r = Unified(path, True)
        r.frequency(14100)
        r.advance(190)
        assert (
            r.info()["raw_counter_khz"] == 14100 and r.info()["measured_khz"] == 14100
        )
        for trim in range(-20, 21):
            r.put(107, trim & 0xFFFFFFFF)
            r.advance(12)
            assert r.get(1) == (14100 * (18000 + trim) + 9000) // 18000, (
                i,
                trim,
                r.get(1),
            )
        r.put(107, 0)
        r.advance(220)
        for invalid in (True, -21, 21, 1.1):
            try:
                preferences.validate(dict(r.prefs, counter_trim=invalid), i)
            except ValueError:
                continue
            raise AssertionError(invalid)
        r.save_preferences(dict(r.prefs, counter_trim=-10))
        r = Unified(path, True)
        r.frequency(14100)
        r.advance(210)
        r.p.rx[1].extend(response("ICOM", 14100))
        r.advance(85)
        s = r.info()
        assert (
            s["raw_counter_khz"],
            s["measured_khz"],
            s["frequency"],
            s["cat_khz"],
            s["comparison"],
        ) == (14100, 14092, 14092, 14100, "frequency mismatch"), (i, s)
        r.frequency(0)
        r.advance(60)
        assert r.get(102) == r.get(1) == 0 and r.get(108) == 14100
        assert transaction(path)[:3] == initial
        return i, r.mult, s["stock_timer_trim"], 41, s["measured_khz"], "PASS"


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f)
        w.writerow("id step_khz stored_trim trim_cases reopened_khz result".split())
        for row in pool.map(trial, range(37)):
            w.writerow(row)
            f.flush()
