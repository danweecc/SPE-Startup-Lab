"""Interrupt a live replacement watch pair, never a real radio."""

from collections import deque
from types import SimpleNamespace

from ready_trials import (
    Path,
    ProcessPoolExecutor,
    TemporaryDirectory,
    Unified,
    VirtualPA,
    catalog,
    csv,
    new_workspace,
    sys,
    uart,
)


def trial(task):
    i, action, offset = task
    with TemporaryDirectory() as td:
        p = Path(td) / "tmp"
        new_workspace(p, i)
        r = Unified(p, True)
        n = catalog()[i]["name"]
        r.frequency(7100)
        r.advance(160)
        r.pa = a = VirtualPA(n, 0, 0.5, 25, supervised=True)
        a.bridge = True
        r.advance(70)
        uart(r, 13)
        r.advance(380)
        assert r.mode == "OPERATE", (r.mode, n)
        r.frequency(14060)
        for j in range(250):
            r.step()
            if r.get(180):
                break
        assert r.get(180), n
        r.advance(offset)
        mask = r.get(180)
        if action == "ptt":
            r.p.port[5] = 0
        if action == "frequency":
            r.frequency(21100)
        if action == "trip":
            r.forced = 1
            r.apply_pins()
        if action == "loss":
            r.p.partner = SimpleNamespace(spi=deque())
        seen = unsafe = 0
        for j in range(350):
            r.step()
            bias = (
                a.output["bias_request"]
                or a.output["bias"]
                or r.get(992)
                or r.mode == "TX"
            )
            seen += bool(bias)
            unsafe += bool(bias and (r.get(96) or r.get(180)))
        row = [n, action, offset, mask, seen, unsafe, r.mode, r.snapshot[1]]
        assert not unsafe and not r.snapshot[1], row
        if action == "trip":
            assert not seen and r.mode in ("HOLD", "FAULT"), row
        if action == "loss":
            assert not seen and r.mode == "FAULT", row
        if action == "ptt" and mask:
            assert not seen, row
        return row


if __name__ == "__main__":
    tasks = [
        (i, action, t)
        for i in range(37)
        for action in ("ptt", "frequency", "trip", "loss")
        for t in ((0, 5, 12, 21, 24, 32, 38, 46) if i in (7, 26) else (0,))
    ]
    with ProcessPoolExecutor(6) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build action offset_ms mask requested_ticks unsafe_ticks end revision".split()
        )
        for row in pool.map(trial, tasks):
            w.writerow(row)
            f.flush()
