"""Test whether the interband decision follows the active CAT input or input 1."""

from cache_trace import (
    rig,
    counter_setup,
    key,
    lines,
    jobs,
    Path,
    sys,
    csv,
    ProcessPoolExecutor,
)
from cat_compare import response
from settings import edit_image


def trial(task):
    job, mode = task
    i, name, b, c = job
    r = rig(job)
    m = r.m
    old = m.ee[0x8029]
    q = counter_setup(r, i)
    m.ee[0x8029] = old
    m.ee[:] = edit_image(
        i,
        bytes(m.ee),
        {
            "cat1": dict(radio="ICOM", baud=9600, civ="DISABLED"),
            "cat2": dict(radio="ICOM", baud=9600, civ="DISABLED"),
        },
    )[0]
    first, second = [v + 8 for v in m.rf["freq"]]
    side = int(mode.startswith("two"))

    def send():
        if mode == "two_warm":
            r.send(response("ICOM", 14160), 1, True)
        r.send(response("ICOM", 14060), 1 - side, True)

    def wait(ms):
        start = r.time
        while r.time - start < ms:
            if (r.time - start) % 200 == 0:
                send()
            r.step()

    r.advance(2200)
    if side:
        if mode in ("two_warm", "two_prior"):
            r.send(response("ICOM", 14160), 1, True)
            r.advance(r.time + 500)
        key(r, 1)
        r.advance(r.time + 500)
    wait(600)
    if any("Standby" in x for x in m.screen()):
        key(r, 13)
    wait(800)
    active = m.c.get(m.rf["input"]) & 1
    band = m.rf["band"] + side * m.rf["stride"]
    before = m.c.get(band) & 255
    r.setptt(1 + side)
    wait(160)
    if mode == "clear1":
        m.c.put(first, 0)
    f1 = m.c.get(first)
    f2 = m.c.get(second)
    q.forward = q.drive = True
    q.khz = 7140
    m.adc[0] = m.adc[2] = 250
    wait(1000)
    return [
        i,
        name,
        mode,
        active + 1,
        before,
        f1,
        f2,
        m.c.get(first),
        m.c.get(second),
        m.c.get(band) & 255,
        lines(r)[6] & 127,
        m.screen()[-1],
    ]


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "id build mode input prior_band held1 held2 final1 final2 final_band marker lcd".split()
        )
        for row in pool.map(
            trial,
            [
                (j, m)
                for j in jobs(Path(sys.argv[1]))
                if j[0] in (0, 7, 15, 22, 23)
                for m in ("one", "clear1", "two_cold", "two_warm", "two_prior")
            ],
        ):
            w.writerow(row)
            f.flush()
