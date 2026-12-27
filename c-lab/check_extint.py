"""Read emulated CPU1 interrupt enable masks, with PTT off and on."""

from switch_study import rig, jobs, Path, ProcessPoolExecutor, sys, csv, cat
from continuous import IO


def sample(job):
    i, name, *_ = job
    r = rig(job)
    values = []
    for stage, dt in enumerate([2200, 500, 700, 300]):
        if stage == 1:
            cat(r, 14050)
        if stage == 2:
            r.setptt(1)
            r.m.adc[0] = r.m.adc[2] = 250
        if stage == 3:
            r.board.faults.add("Drive trip")
        mask = 0
        for _ in range(2 * dt):
            r.step()
            mask |= r.m.c.get(IO + 0x81060)
        values.append(mask)
    return [
        i,
        name,
        *map(hex, values),
        any(bool(v & 32768) for v in values),
        any(bool(v & 524288) for v in values),
    ]


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f)
        w.writerow("id build boot rx tx trip INT3 INT4".split())
        for row in pool.map(sample, jobs(Path(sys.argv[1]))):
            w.writerow(row)
            f.flush()
