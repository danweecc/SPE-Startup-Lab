"""MIPS CPU1 cold boots from torn physical pages. No host rollback."""

from unified import Unified, new_workspace, transaction
from serial_config import Link, Local, crc, request
from tempfile import TemporaryDirectory
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import json


def run(i, cpu=0, point=None):
    with TemporaryDirectory() as td:
        p = Path(td) / "cut"
        new_workspace(p, i)
        r = Unified(p, True, strict=bool(cpu))
        r.frequency(14050)
        r.advance(150)
        r.features_on(3)
        old = bytes(r.m.ee)
        l = Link(Local(r))
        target = bytes([127, 25, 66]) * 40
        off = l.size - len(target)

        def begin():
            l.rpc(2, off, len(target).to_bytes(2, "little"))
            for j in range(0, len(target), 60):
                l.rpc(3, off + j, target[j : j + 60])
            r.send(request(4, l.key, l.size, crc(target)))

        def until(test):
            for _ in range(3000):
                r.step()
                if test():
                    return
            raise AssertionError((i, r.mode, r.get(137), r.pages.stats, r.get(141)))

        begin()
        if cpu:
            from single_reset import restart
            if point == "pending":
                until(lambda: r.pages.stats["target"] >= 1 and r.pages.pending
                      and r.pages.pending[1] < 262144)
            elif point == "ack":
                until(lambda: r.pages.stats["target"] >= 1
                      and r.pages.aux[64:128] == bytes([255]) * 64)
            else:
                raise ValueError(point)
            assert r.get(137) == 1
            assert r.m.pads.f.level(2) == "H" and r.p.pads.b.level(0x4000) == "H"
            for pin in (r.m.pads.f, r.p.pads.b):
                assert all(event[3] in ("Z", "H") for event in pin.events), pin.events
            survivor = r.p if cpu == 1 else r.m
            prior = survivor.now
            restart(r, cpu, interrupt=True)
            for _ in range(1600):
                r.step()
                assert not r.m.report()["permit"] and not r.p.report()["permit"]
                if r.get(137) == 0 and survivor.now > prior + 3600000 and r.mode == "STANDBY":
                    break
            image = bytes(r.m.ee)
            assert r.get(137) == 0 and survivor.now > prior and r.mode == "STANDBY"
            assert (r.p if cpu == 1 else r.m) is survivor
            assert image == transaction(p)[2]
            outcome = "old" if image == old else "new"
            if outcome == "new":
                assert l.pack(image)[off:] == target and l.pack(image)[:off] == l.pack(old)[:off]
            expected = "old" if cpu == 1 and point == "pending" else "new"
            assert outcome == expected, (i, cpu, point, outcome, r.mode)
            assert Unified(p, True, strict=True).snapshot[2] == image
            assert r.m.pads.f.level(2) == "H"
            assert all(r.p.pads.b.level(bit) == "H" for bit in (0x4000, 0x8000))
            assert not r.m.dispatch.watchdog and not r.p.dispatch.watchdog
            return [i, cpu, point, outcome, r.mode, r.get(137)]
        until(
            lambda: (
                r.pages.stats["target"] >= 1
                and r.pages.pending
                and r.pages.pending[1] < 262144
            )
        )
        r.pages.cut(31)
        assert bytes(r.m.ee) != old
        r = Unified(p, True)
        assert bytes(r.m.ee) == old and transaction(p)[2] == old
        r.frequency(14050)
        r.advance(150)
        r.features_on(3)
        l = Link(Local(r))
        begin()
        until(
            lambda: (
                r.pages.stats["target"] >= 1
                and r.pages.aux[64:128] == bytes([255]) * 64
            )
        )
        assert r.get(137) == 1
        new = bytes(r.m.ee)
        assert new != old and l.pack(new)[off:] == target
        r = Unified(p, True)
        assert bytes(r.m.ee) == new and transaction(p)[2] == new
        return dict(profile=i, torn_target="old", lost_ack="new")


def independent(task):
    return run(*task)


if __name__ == "__main__":
    import csv
    import sys

    if len(sys.argv) == 3 and sys.argv[1] == "--independent":
        tasks = [(i, c, p) for i in range(37) for c in (1, 2) for p in ("pending", "ack")]
        with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow("id cpu cut recovered mode transfer".split())
            for row in pool.map(independent, tasks):
                w.writerow(row)
                f.flush()
        sys.exit(0)

    with ProcessPoolExecutor(4) as pool:
        for row in pool.map(run, range(37)):
            print(json.dumps(row), flush=True)
