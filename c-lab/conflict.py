"""Separate stimuli for CAT and the gated virtual frequency counter."""

from input_study import (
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
from collections import Counter


def trial(job):
    i, name, *_ = job
    r = rig(job)
    m = r.m
    if "--retune" in sys.argv:
        for slot in range(96, 121):
            a = 0x10400 + 3 * slot
            m.ee[a : a + 3] = bytes([slot, slot + 100, 0])
    old = m.ee[0x8029]
    q = counter_setup(r, i)
    m.ee[0x8029] = old
    r.advance(2200)
    cat(r, 14060)
    r.advance(r.time + 480)
    if any("Standby" in x for x in m.screen()):
        key(r, 13)
    r.advance(r.time + 600)
    rows = []

    def phase(label, khz, report, ms):
        q.khz = khz
        q.forward = q.drive = bool(khz)
        m.adc[0] = m.adc[2] = 250 if khz else 0
        start = r.time
        observed = Counter()
        counts = 0
        bias = 0
        while r.time < start + ms:
            if report and (r.time - start) % 200 == 0:
                cat(r, report)
            r.step()
            counts += int(r.board.count > 0)
            bias += lines(r)[0]
            val = (
                m.c.get(m.rf["freq"][0]),
                m.c.get(m.rf["band"]) & 255,
                lines(r)[6] & 127,
            )
            observed[val] += 1
        lcd = " ".join(x.strip(" ~") for x in m.screen() if x.strip(" ~"))
        rows.append(
            [
                i,
                name,
                label,
                khz,
                report,
                counts,
                bias,
                *val,
                " ".join(f"{a}/{b}/{c}={n}" for (a, b, c), n in observed.items()),
                lcd,
            ]
        )

    phase("rx", 0, 14060, 400)
    r.setptt(1)
    phase("ptt", 0, 14060, 160)
    if "--retune" in sys.argv:
        phase("first", 7140, 14060, 1000)
        q.forward = q.drive = False
        m.adc[0] = m.adc[2] = 0
        r.setptt(0)
        phase("repeat", 0, 14060, 2300)
        phase("plus_one", 0, 14061, 1300)
        phase("new_slot", 0, 14160, 1300)
        return rows
    if "--direct" in sys.argv:
        phase("start_conflict", 7140, 14060, 1250)
        phase("rf_stops", 0, 14060, 1450)
        phase("rf_returns", 7140, 14060, 1000)
        q.forward = q.drive = False
        m.adc[0] = m.adc[2] = 0
        r.setptt(0)
        phase("same_after_release", 0, 14060, 2200)
        return rows
    phase("agree", 14060, 14060, 650)
    phase("other_slot", 14160, 14060, 700)
    phase("other_band", 7140, 14060, 850)
    phase("cat_silent", 7140, 0, 2400)
    phase("cat_returns", 7140, 14060, 750)
    phase("cat_moves", 7140, 21270, 750)
    q.forward = q.drive = False
    m.adc[0] = m.adc[2] = 0
    r.setptt(0)
    phase("release", 0, 21270, 650)
    phase("rx_wait", 0, 21270, 2200)
    phase("rx_change", 0, 14060, 1250)
    return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "id build phase counter cat count_samples rf1_high_samples freq band marked_slot path lcd".split()
        )
        for rows in pool.map(trial, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()
