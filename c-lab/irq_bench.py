"""Deterministic CPU1 capture and throughput comparison. Offline, no COM devices."""

from unified import Unified, new_workspace, catalog
from continuous import IO
import time, csv, sys
from tempfile import TemporaryDirectory
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path


def polling(r):
    c = r.m.c
    c.put(IO + 0x81060, c.get(IO + 0x81060) & ~0x88000)


def signal(r, mask):
    r.forced = mask
    r.apply_pins()


def task(a):
    i, irq, workload, repeat = a
    with TemporaryDirectory() as td:
        p = Path(td) / "test.db"
        new_workspace(p, i)
        r = Unified(p, True)
        r.frequency(14050)
        r.advance(130)
        if not irq:
            polling(r)
        if workload == "storm":
            # Start both trials already faulted to equalize the LCD workload.
            signal(r, 3)
            r.step()
            signal(r, 0)
            r.step()
            assert r.mode == "FAULT"
        prior = r.protection_history()
        n = 1000 if workload != "profiles" else 160
        r.m.tx[1].clear()
        start = r.m.irqs[0]
        lcd = r.m.writes
        begin = time.perf_counter()
        for j in range(n):
            if workload == "profiles":
                if j == 20:
                    signal(r, 1)
                if j == 24:
                    signal(r, 0)
                if j == 60:
                    signal(r, 2)
                    signal(r, 0)
                if j == 100:
                    signal(r, 3)
                    signal(r, 0)
            if workload in ("traffic", "storm"):
                if j % 8 == 0:
                    cmd = 128 if j % 16 == 0 else 144
                    r.send(bytes([85, 85, 85, 1, cmd, cmd]))
                if j % 40 == 0:
                    r.put(111, 12)
                if j % (1 if workload == "storm" else 50) == 0:
                    signal(r, 3 if workload == "storm" else 1)
                    signal(r, 0)
            if workload == "held" and j % 50 in (0, 10):
                signal(r, 1 if j % 50 == 0 else 0)
            r.step()
        elapsed = time.perf_counter() - begin
        h = r.protection_history()
        expected = {
            "profiles": 4 if irq else 1,
            "idle": 0,
            "traffic": 20 if irq else 0,
            "storm": 2000 if irq else 0,
            "held": 20,
        }[workload]
        assert h["count"] - prior["count"] == expected, (a, h)
        assert r.m.irqs[0] - start == n and not r.info()["PA"] and not r.m.changes
        if workload == "profiles":
            assert h["events"][0]["duration"] == 2 and h["events"][0]["irq"] == irq
        return dict(
            id=i,
            build=catalog()[i]["name"],
            irq=int(irq),
            test=workload,
            rep=repeat,
            ms=n / 2,
            wall_s=elapsed,
            speed=n / 2000 / elapsed,
            events=h["count"] - prior["count"],
            int3=h["interrupts"][0] - prior["interrupts"][0],
            int4=h["interrupts"][1] - prior["interrupts"][1],
            ticks=n,
            tx_bytes=len(r.m.tx[1]),
            lcd_writes=r.m.writes - lcd,
        )


if __name__ == "__main__":
    d = Path(sys.argv[1])
    profiles = "--profiles" in sys.argv
    cases = (
        [(i, k, "profiles", 0) for i in range(37) for k in (False, True)]
        if profiles
        else [
            (7, k, w, j)
            for j in range(3)
            for w in ("idle", "held", "traffic", "storm")
            for k in ([False, True] if j % 2 == 0 else [True, False])
        ]
    )
    with (
        ProcessPoolExecutor(4 if profiles else 1) as pool,
        open(d, "w", newline="") as f,
    ):
        w = None
        for row in pool.map(task, cases):
            if w is None:
                w = csv.DictWriter(f, row)
                w.writeheader()
            w.writerow(row)
            f.flush()
