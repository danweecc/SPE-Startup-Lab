"""Continuous virtual drive on the TR0003 14.050 MHz load. No physical port."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from peer_trials import Unified, catalog, new_workspace


def trial(task):
    i, budget, offset = task
    with TemporaryDirectory() as td:
        path = Path(td) / "offline"
        new_workspace(path, i)
        r = Unified(path, True, strict=True)
        r.load = complex(82.8145, 27.4115)
        r.frequency(14050)
        r.advance(190)
        before = bytes(r.m.ee)
        r.put(168, budget)
        start = r.time
        r.panel_press(9)
        assert r.get(109)
        if offset:
            # Advance elapsed time only, leaving the detector and timer running.
            from phase_replay import symbols
            addr = symbols()["search_started"] & 0x1fffffff
            r.m.c.put(addr, (r.m.c.get(addr) - offset) & 0xffffffff)
        seen = set()
        previous = None
        changes = 0
        while r.get(109) and r.time - start < 21000:
            r.step()
            current = r.contacts.network
            if current != previous:
                changes += 1
                seen.add(current)
                previous = current
            assert r.carrier and not r.m.report()["permit"] and not r.p.report()["permit"]
        elapsed = r.time - start
        assert not r.get(109)
        r.advance(200)
        delta = sum(a != b for a, b in zip(before, r.m.ee))
        timeout, mode, notice = r.get(1021), r.mode, r.notice
        retry = None
        if budget or offset:
            limit = budget or 20000
            assert limit <= timeout <= limit + 1 and not delta, (i, r.get(1021), delta)
            assert not r.get(137) and not r.get(956) and not r.get(109)
            r.put(168, 0)
            r.panel_press(9)
            assert r.get(109) and not r.get(1021)
            r.advance(700)
            retry = r.notice
            assert retry == "ATU saved" and r.mode == "STANDBY", (i, retry, r.mode)
        return [catalog()[i]["name"], budget, offset, elapsed, timeout, changes,
                len(seen), delta, mode, notice, retry]


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build override_ms offset_ms elapsed_ms timeout_ms transitions distinct changed_bytes mode notice retry".split())
        for result in pool.map(trial, [(i, b, t) for b, t in ((100, 0), (0, 19900), (0, 0)) for i in range(37)]):
            w.writerow(result)
            f.flush()
