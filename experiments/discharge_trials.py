"""Offline shutdown at controlled voltage feedback, remote request released."""

from rail_transitions import (
    Checkpoint,
    Path,
    ProcessPoolExecutor,
    configured,
    csv,
    jobs,
    os,
    profiles,
    reading,
    sys,
)


def run(job):
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    p.port[6] = 32768
    info = profiles()[m.spec["sha"]]
    with r.cores(False):
        r.advance(3500)
    snap = Checkpoint(r)
    out = []
    for adc in (0, 37, 39, 500):
        snap.restore()
        with r.cores(False):
            p.adc[1] = adc
            r.advance(r.time + 700)
            v = reading(m, info)["actual"]
            r.press(10)
            start = r.time
            first = None
            stages = []
            for i in range(160):
                if i == 100:
                    p.adc[1] = 0
                r.advance(r.time + 50)
                if not (m.pm & 4) and first is None:
                    first = int(r.time - start)
                if i in (39, 99, 159):
                    stages.extend(
                        [
                            reading(m, info)["actual"],
                            m.pm & 7,
                            " ".join(" ".join(m.screen()).replace("~", " ").split())[
                                :25
                            ].strip(),
                        ]
                    )
            out.append([job[1], adc, v, first, *stages])
    return out


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(7) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build adc V10 PM2_low_ms V2 PM2s text2 V5 PM5s text5 V8 PM8s text8".split()
        )
        for rows in pool.map(run, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()
