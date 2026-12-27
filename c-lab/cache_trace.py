"""Map stock CPU1 row comparison and replay independent CAT and RF stimuli."""

from conflict import (
    rig,
    cat,
    counter_setup,
    lines,
    key,
    jobs,
    Path,
    sys,
    csv,
    ProcessPoolExecutor,
)
from fw import dis


def mapping(job):
    i, name, b, _ = job
    d = dis(b)
    gp = 65536 + int(d[0x102C].split()[-1], 0)

    def addr(k):
        return gp + int(d[k].split()[-1].split("(")[0], 0)

    off = 2 if i == 24 else 8

    def load(k):
        return d.get(k, "").startswith("lhu ") and f", {off}(" in d[k]

    hits = [
        k
        for k in d
        if load(k)
        and d.get(k + 4, "").startswith("beq ")
        and d.get(k + 8, "").startswith("lbu ")
        and any(load(k - t) for t in [4, 12])
        and any(d.get(k + t, "").startswith("sb $zero,") for t in [12, 16])
    ]
    assert len(hits) == 1, (i, hits)
    k = hits[0]
    gate = addr(k + 8)
    ptr = next(
        x
        for x in range(k - 4, k - 40, -4)
        if d[x].startswith("lw ") and "($gp)" in d[x]
    )
    test = int(d[k + 4].split()[-1], 0)
    assert d[test].startswith("bnez ") and addr(test + 4) == addr(ptr), (i, d[test])
    (writer,) = [
        x
        for x, v in d.items()
        if v.startswith("sb ") and "$zero" not in v and v.endswith(d[k + 8].split()[-1])
    ]
    return gate, addr(ptr), off, test, writer, k + 4


def replay(args):
    job, mode = args
    i, name, b, _ = job
    gate, ptr, off, test, writer, cmp = mapping(job)
    r = rig(job)
    m = r.m
    for s in range(96, 121):
        a = 0x10400 + s * 3
        m.ee[a : a + 3] = bytes([s, s + 100, 0])
    old = m.ee[0x8029]
    q = counter_setup(r, i)
    m.ee[0x8029] = old
    if mode == "address":
        m.ee[0x80E4] = 0xA4
    if mode == "kenwood":
        from settings import choices, edit_image

        row = next(
            x for x in choices(i) if x["radio"] == "KENWOOD" and x["bit7"] != "1"
        )
        m.ee[:] = edit_image(
            i,
            bytes(m.ee),
            dict(cat1=dict(radio="KENWOOD", option=row["option"], baud=9600)),
        )[0]
    band = m.rf["band"]
    active = (band + 2) & ~1
    rows = []

    def send(k):
        if mode == "kenwood":
            r.send(f"FA{k * 1000:011d};".encode(), 1, True)
        else:
            cat(r, k)

    def phase(label, rf, k, duration):
        q.khz = rf
        q.forward = q.drive = bool(rf)
        m.adc[0] = m.adc[2] = 250 if rf else 0
        t = r.time
        seen = set()
        transitions = []
        prev = None
        while r.time < t + duration:
            if (r.time - t) % 200 == 0 and k:
                send(k)
            r.step()
            seen.add(m.c.get(m.rf["freq"][0]))
            value = (
                m.c.get(gate) & 255,
                m.c.get(band) & 255,
                m.c.get(active) & 65535,
                lines(r)[6] & 127,
            )
            if prev != value:
                transitions.append(str(r.time - t) + "=" + "/".join(map(str, value)))
                prev = value
        p = m.c.get(ptr)
        ident = (
            int.from_bytes(b[(p & 0x7FFFF) + off : (p & 0x7FFFF) + off + 2], "little")
            if p
            else None
        )
        rows.append(
            [
                i,
                name,
                mode,
                label,
                rf,
                k,
                " ".join(map(str, sorted(seen))),
                hex(ptr),
                hex(p),
                off,
                ident,
                hex(gate),
                hex(active),
                *value,
                hex(cmp),
                hex(test),
                hex(writer),
                " ".join(transitions),
            ]
        )

    r.advance(2200)
    send(14060)
    r.advance(r.time + 480)
    if any("Standby" in x for x in m.screen()):
        key(r, 13)
    r.advance(r.time + 600)
    phase("before", 0, 14060, 400)
    r.setptt(1)
    phase("ptt", 0, 14060, 160)
    phase("tx", 7140, 14060, 1000)
    r.setptt(0)
    phase("repeat", 0, 14060, 1600)
    if mode == "clear":
        m.u.mem_write(gate, b"\0")
        phase("clear", 0, 14061, 1000)
    elif mode == "boundary":
        hi = (
            14099  # test both sides of 14.100 MHz, including overlapping 2011 endpoints
        )
        phase("end", 0, hi, 850)
        phase("next", 0, hi + 1, 1050)
    return rows


if __name__ == "__main__":
    tasks = [
        (job, mode)
        for job in jobs(Path(sys.argv[1]))
        for mode in sys.argv[3:]
        if mode != "address"
        or job[0] in (0, 1, 2, 6, 7, 8, 15, 16, 17, 18, 19, 22, 23, 25, 28, 34, 35, 36)
    ]
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "id build mode phase rf cat seen ptr_cell record offset cached gate_cell active_cell gate band active marker compare_pc gate_pc set_pc transitions".split()
        )
        for rows in pool.map(replay, tasks):
            w.writerows(rows)
            f.flush()
