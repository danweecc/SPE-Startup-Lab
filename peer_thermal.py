"""Independent CPU2 sensor stimuli with capture inputs sustained."""

from board_events import (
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
    i, n, *_ = job
    r = keyed(job)
    with r.cores(False):
        r.advance(r.time + 500)
    snap = Checkpoint(r)
    rows = []
    cases = [(75, 75), (75, 160), (160, 75), (160, 160)]
    if n.endswith("pk1"):
        cases += [
            (75, x)
            for x in (
                0,
                45,
                60,
                85,
                95,
                105,
                115,
                125,
                135,
                145,
                155,
                156,
                157,
                158,
                159,
                180,
                220,
            )
        ] + [(125, 160), (160, 125)]
    relay = "--relay" in sys.argv
    if relay:
        cases = [(75, 160), (160, 75)]
    for a, b in cases:
        snap.restore()
        with r.cores(False):
            r.delta = 18000
            s = r.time
            r.p.adc[0], r.p.adc[8] = (75, a) if relay else (a, b)
            first = None
            for k in range(200):
                for j in range(1, 6):
                    r.p.flag(0x81030, 1 << (1 + j * 4))
                r.m.flag(0x81030, 512)
                if relay:
                    for _ in range(20):
                        r.step()
                        if r.m.spi and r.m.spi[0] >> 26 == 1:
                            r.m.spi[0] = (1 << 26) | (b << 16) | 75
                else:
                    r.advance(r.time + 10)
                if first is None and r.m.lines[5] & 2:
                    first = k * 10 + 10
            reports = {w >> 26: w for _, t, _, w, *_ in r.trace if t > s and w}
            rows.append(
                [
                    n,
                    a,
                    b,
                    hex(reports.get(1, 0)),
                    first,
                    r.p.lines[5] & 1,
                    r.p.c.get(0x1F803020) & 65535,
                    r.p.c.get(0x1F803220) & 65535,
                    " ".join(" ".join(r.m.screen()).replace("~", " ").split()),
                ]
            )
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            (
                "build physical_AN8 delivered_AN8 tag01 RF1_ms RF0 OC1 OC2 display"
                if "--relay" in sys.argv
                else "build AN0 AN8 tag01 RF1_ms RF0 OC1 OC2 display"
            ).split()
        )
        for rows in pool.map(
            run,
            (
                j
                for j in jobs(Path(sys.argv[1]))
                if j[1].endswith("pk1") or "--pk1" not in sys.argv
            ),
        ):
            w.writerows(rows)
            f.flush()
