"""Tag the two virtual PC tables and visit the band keys on both inputs."""

from probe_inputs import jobs, Path, sys, csv, ProcessPoolExecutor, configured


def trial(job):
    i, name, b, c = job
    r = configured(job, False, True)
    m = r.m
    m.ee[0x8200:0x8248] = (
        bytes(j % 39 + 4 for j in range(72))
        if "--low" in sys.argv
        else bytes(range(100, 28, -1))
        if "--reverse" in sys.argv
        else bytes(range(1, 73))
    )
    # Both sides CAT NONE, using the matching configured fixture's option.
    m.ee[0x8044] = m.ee[0x8029]
    r.p.port[6] = r.p.port.get(6, 0) | 32768
    r.advance(2350)
    if "Standby" not in "".join(m.screen()):
        r.advance(11350)
    out = []
    for s in range(2):
        if s:
            r.press(1)
            r.advance(r.time + 500)
        for n in range(13):
            r.trace.clear()
            r.press(3)
            r.advance(r.time + 390)
            side = m.c.get(m.rf["input"]) & 1
            row = m.c.get(m.rf["band"] + m.rf["stride"] * side) & 255
            words = [t[2] for t in r.trace if t[2] >> 26 == 50]
            fields = [x.strip() for x in m.screen()[-1].split("~")]
            v = (words[-1] >> (side * 8)) & 255 if words else None
            tag = 101 - v if v and "--reverse" in sys.argv else v
            out.append(
                [
                    i,
                    name,
                    side + 1,
                    row,
                    fields[1] if len(fields) > 1 else "?",
                    next(
                        (
                            x
                            for x in fields
                            if x in ("MID", "LOW", "MAX", "HIGH", "FULL")
                        ),
                        "?",
                    ),
                    v,
                    hex(0x8200 + tag - 1)
                    if "--low" not in sys.argv and tag and i != 24 and 1 <= tag <= 72
                    else "",
                ]
            )
    return out


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f)
        w.writerow("id build input row band level selected tagged_source".split())
        for rows in pool.map(trial, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()
