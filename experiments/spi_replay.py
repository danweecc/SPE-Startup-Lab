"""Inject one extra application word in an idle simulated slot."""

from peer_thermal import (
    Checkpoint,
    Path,
    ProcessPoolExecutor,
    csv,
    jobs,
    keyed,
    os,
    sys,
)


def run(job):
    r = keyed(job)
    m, p = r.m, r.p
    rows = []
    with r.cores(False):
        r.delta = 18000
        r.advance(r.time + 500)

    def measure():
        return (
            p.lines[1] >> 14 & 3,
            p.lines[5] & 1,
            p.lines.get(6, 0) & 3,
            p.i2c.word(33),
            m.lines[5] >> 1 & 1,
        )

    def test(phase):
        snap = Checkpoint(r)
        status = next(a for _, t, a, *_ in reversed(r.trace) if a >> 26 == 35)
        for case, w in [
            ("control", 0),
            ("release", 0xC0000000),
            ("operate_flip", status ^ 64),
            ("route_flip", status ^ 2),
            ("input_flip", status ^ 1),
            ("power_flip", status ^ 16),
            ("prior", prior),
        ]:
            snap.restore()
            with r.cores(False):
                for _ in range(50):
                    r.step()
                    if list(p.spi) == [0]:
                        break
                assert list(p.spi) == [0]
                p.spi[0] = w
                old = measure()
                s = r.time
                for k in range(161):
                    cur = measure()
                    if k == 0 or cur != old or k == 160:
                        rows.append(
                            [job[1], phase, case, hex(status), hex(w), r.time - s, *cur]
                        )
                    old = cur
                    r.step()
        snap.restore()

    prior = next(a for _, t, a, *_ in reversed(r.trace) if a >> 26 == 35)
    test("keyed")
    with r.cores(False):
        r.setptt(0)
        r.advance(r.time + 500)
        r.press(13)
        r.advance(r.time + 800)
    test("after_key13")
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build phase case status injected ms mask RF0 RG01 aux RF1".split())
        for rows in pool.map(run, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()
