"""Offline original firmware. PTT remains asserted during counter transitions."""

from switch_study import (
    rig,
    lines,
    jobs,
    key,
    Path,
    ProcessPoolExecutor,
)
from input_study import counter_setup
import sys, json


def replay(args, observe=None):
    job, kind, *offset = args
    i, name, *_ = job
    r = rig(job)
    m = r.m
    q = counter_setup(r, i)
    r.advance(2200)
    if any("CAT NONE" in line for line in m.screen()):
        r.advance(9000)
    if any("Standby" in s for s in m.screen()):
        key(r, 13)
    r.advance(r.time + 500)

    phases = []
    for khz, dt in [
        (0, 160),
        (14060, 750 + (offset[0] if offset else 0)),
        (7140, 800),
        (7160, 800 if kind == "control" else 1900),
        (-1, 500),
    ]:
        t = r.time
        q.khz = max(khz, 0)
        changes = []

        def snap():
            cur = [
                *lines(r),
                m.lines.get(6, 0) & 3,
                *m.pots,
                (m.port.get(0, 0) >> 14) & 3,
                r.p.lines.get(6, 0) & 3,
                m.lines.get(3, 0) >> 6 & 1,
                m.lines.get(3, 0) >> 7 & 1,
            ]
            if not changes or changes[-1][1:] != cur:
                changes.append([r.time - t, *cur])

        snap()
        if observe:
            observe(r, khz, None)
        if khz == 0:
            r.setptt(1)
        if khz == 14060:
            q.forward = q.drive = True
            m.adc[0] = m.adc[2] = 250
        if khz == -1:
            q.forward = q.drive = False
            m.adc[0] = m.adc[2] = 0
            r.board.faults.clear()
            r.setptt(0)
        alarm = None
        while r.time < t + dt:
            ms = r.time - t
            if khz == 7160 and kind != "control" and ms in (50, 100):
                if ms == 50:
                    r.board.faults.add(
                        "Drive trip" if kind.startswith("drive") else "SWR trip"
                    )
                elif kind.endswith("pulse"):
                    r.board.faults.clear()
            if observe:
                observe(r, khz, ms)
            r.step()
            snap()
            if (
                alarm is None
                and (r.time - t) % 5 == 0
                and "WARNING" in " ".join(m.screen()[:3])
            ):
                alarm = r.time - t
        phase = dict(khz=khz, edges=changes, warning=alarm, lcd=m.screen())
        if observe:
            phase.update(observe(r, khz, "end"))
        phases.append(phase)
    return dict(id=i, build=name, case=kind, phases=phases)


if __name__ == "__main__":
    root, out, workers, *cases = sys.argv[1:]
    with ProcessPoolExecutor(int(workers)) as pool, open(out, "w") as f:
        for row in pool.map(replay, [(j, c) for c in cases for j in jobs(Path(root))]):
            print(json.dumps(row), file=f, flush=True)
