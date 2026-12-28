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
        if cpu==3:
            from warm_matrix import VirtualPA, catalog, frame
            r.pa=VirtualPA(catalog()[i]["name"],8,.5,25,supervised=True)
            r.peer_board()
            r.advance(50)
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
            if cpu==3:
                m,pic2 = r.m,r.p
                r.send(frame(10)+frame(0xa6))
                until(lambda: r.mode=="OFF")
                assert not r.pages.pending and not r.pages.request and not r.get(137)
                assert r.m is m and r.p is pic2
                saved=transaction(p)[2]
                assert l.pack(saved)==l.pack(old)[:off]+target and saved==bytes(r.m.ee)
                for _ in range(6000):
                    r.step()
                    assert not r.m.report()["permit"] and not r.p.report()["permit"]
                    if r.m is not m:
                        break
                assert r.m is not m and r.p is not pic2 and r.mode=="HOLD"
                r.frequency(14050)
                r.advance(150)
                assert r.mode=="STANDBY" and saved==bytes(r.m.ee)==transaction(p)[2]
                return [i,"pair",point,"new","OFF",r.get(137),r.mode]
            survivor = r.p if cpu == 1 else r.m
            prior = survivor.now
            ids = (r.get(131),r.p.session)
            restart(r, cpu, interrupt=True)
            for _ in range(1600):
                r.step()
                assert not r.m.report()["permit"] and not r.p.report()["permit"]
                if r.get(137) == 0 and survivor.now > prior + 3600000 and r.mode == "FAULT":
                    break
            image = bytes(r.m.ee)
            assert r.get(137) == 0 and survivor.now > prior and r.mode == "FAULT"
            assert (r.p if cpu == 1 else r.m) is survivor
            assert image == transaction(p)[2]
            outcome = "old" if image == old else "new"
            if outcome == "new":
                assert l.pack(image)[off:] == target and l.pack(image)[:off] == l.pack(old)[:off]
            expected = "old" if point == "pending" else "new"
            assert outcome == expected, (i, cpu, point, outcome, r.mode)
            assert Unified(p, True, strict=True).snapshot[2] == image
            assert r.m.pads.f.level(2) == "H"
            assert all(r.p.pads.b.level(bit) == "H" for bit in (0x4000, 0x8000))
            assert not r.m.dispatch.watchdog and not r.p.dispatch.watchdog
            assert not r.get(943) and not r.get(960) and not r.get(992)
            assert (r.get(131) != ids[0], r.p.session != ids[1]) == (cpu==1,cpu==2)
            both = (r.get(131),r.p.session)
            r.reset("manual")
            r.frequency(14050)
            r.advance(150)
            assert r.get(943) and r.mode=="STANDBY" and r.get(942)==r.p.session
            assert r.get(131)!=both[0] and r.p.session!=both[1]
            assert bytes(r.m.ee)==image and transaction(p)[2]==image
            return [i, cpu, point, outcome, "FAULT", r.get(137), r.mode]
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

    if len(sys.argv) == 3 and sys.argv[1] in ("--independent","--shutdown"):
        tasks = [(i, c, p) for i in range(37) for c in (1, 2) for p in ("pending", "ack")]
        if sys.argv[1]=="--shutdown":
            tasks = [(i,3,"pending") for i in range(37)]
        with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow("id cpu cut recovered mode transfer paired_reboot".split())
            for row in pool.map(independent, tasks):
                w.writerow(row)
                f.flush()
        sys.exit(0)

    with ProcessPoolExecutor(4) as pool:
        for row in pool.map(run, range(37)):
            print(json.dumps(row), flush=True)
