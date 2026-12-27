"""MIPS CPU1 cold boots from torn physical pages. No host rollback."""

from unified import Unified, new_workspace, transaction
from serial_config import Link, Local, crc, request
from tempfile import TemporaryDirectory
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import json


def run(i):
    with TemporaryDirectory() as td:
        p = Path(td) / "cut"
        new_workspace(p, i)
        r = Unified(p, True)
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


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        for row in pool.map(run, range(37)):
            print(json.dumps(row), flush=True)
