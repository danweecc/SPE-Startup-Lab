"""Paired stock counter/drive replays with a delayed comparator pulse."""

from bias_probe import replay, lines, jobs, Path, ProcessPoolExecutor, sys
import csv


def trial(job):
    def run(adc, trip, t=0):
        values = []

        def observe(r, f, ms):
            if ms == "end":
                return {}
            if ms is None or f <= 0:
                return
            m = r.m
            m.adc[4] = adc
            if trip and f == 14060:
                if ms == t:
                    r.board.faults.add(trip)
                if ms == t + 50:
                    r.board.faults.clear()
            values.append(
                (
                    f,
                    ms,
                    lines(r)[0],
                    tuple(m.pots),
                    m.lines.get(6, 0) & 3,
                    (m.port.get(0, 0) >> 14) & 3,
                )
            )

        replay((job, "control"), observe)
        return values

    a = run(0, None)
    b = run(1023, None)

    def summarize(v):
        t = [x[1] for x in v if x[0] == 14060 and x[2]]
        return [min(t, default=-1), len(t), sum(1 for x in v if x[2])]

    def pulse(name):
        t = 520
        v = run(0, name, t)
        assert all(
            x[5] == (2 if name == "Drive trip" else 1)
            for x in v
            if x[0] == 14060 and t + 2 <= x[1] < t + 50
        ), (job[0], name, {x[5] for x in v if x[0] == 14060 and t + 2 <= x[1] < t + 50})
        return [
            sum(x[2] for x in v if x[0] == 14060 and t - 5 <= x[1] < t),
            sum(x[2] for x in v if x[0] == 14060 and t + 10 <= x[1] < t + 50),
            next((x[1] - t for x in v if x[0] == 14060 and x[1] >= t and x[2]), -1),
        ]

    assert len(a) == len(b)
    return [
        *job[:2],
        *summarize(a),
        *summarize(b),
        *[sum(x[k] != y[k] for x, y in zip(a, b)) for k in [2, 3, 4]],
        *pulse("Drive trip"),
        *pulse("SWR trip"),
    ]


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "id build rf1_first rf1_count20 rf1_total rf1_first_high rf1_count20_high rf1_total_high diff_rf1 diff_pots diff_alc drive_before drive_during drive_inhibit_ms swr_before swr_during swr_inhibit_ms".split()
        )
        for row in pool.map(trial, jobs(Path(sys.argv[1]))):
            w.writerow(row)
            f.flush()
