"""Differential virtual AN4 sweep. Comparator pins remain independent."""

from probe_inputs import jobs, Path, sys, csv, ProcessPoolExecutor, configured


def trial(job):
    i, name, *_ = job

    def sweep(drive):
        r = configured(job, True, True)
        m = r.m
        r.advance(2100)
        r.press(13)
        r.advance(r.time + 550)
        samples = []
        for n in range(3):
            if n:
                r.press(11)
                r.advance(r.time + 550)
            r.setptt(1)
            r.advance(r.time + 200)
            m.adc[:6] = [160, 10, 160, 10, drive, 75]
            for elapsed in [50, 200, 500]:
                r.advance(r.time + elapsed)
                samples.append(
                    (
                        tuple(m.pots),
                        m.lines.get(6, 0) & 3,
                        (m.lines.get(5, 0) >> 1) & 1,
                        m.led,
                        tuple(m.screen()),
                        int.from_bytes(m.u.mem_read(peak, 2), "little"),
                    )
                )
            m.adc[:5] = [0] * 5
            r.setptt(0)
            r.advance(r.time + 500)
        return samples

    peak = int(job[-1], 16)
    job = job[:-1]
    a, b = sweep(0), sweep(1023)
    return [
        i,
        name,
        len(a),
        sum(x[-1] == 0 and y[-1] == 1023 for x, y in zip(a, b)),
        sum(x[2] for x in a),
        *[sum(x[k] != y[k] for x, y in zip(a, b)) for k in range(5)],
    ]


if __name__ == "__main__":
    rows = list(csv.DictReader(open(sys.argv[2])))
    with ProcessPoolExecutor(6) as pool, open(sys.argv[3], "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(
            "id build samples peak_verified bias_high pot_diff alc_diff bias_diff led_diff lcd_diff".split()
        )
        for row in pool.map(
            trial, [(*j, rows[j[0]]["an4_max"]) for j in jobs(Path(sys.argv[1]))]
        ):
            wr.writerow(row)
            f.flush()
