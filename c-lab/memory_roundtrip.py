"""Require a real virtual EEPROM round trip on each replacement profile."""

from continuous_test import uart, check
from unified import Unified, new_workspace, transaction, catalog, Path
from tempfile import TemporaryDirectory
from concurrent.futures import ProcessPoolExecutor
import csv, sys


def trial(i):
    with TemporaryDirectory() as td:
        path = Path(td) / "memory.db"
        new_workspace(path, i)

        def start():
            r = Unified(path, True)
            r.frequency(14050)
            r.advance(120)
            check(r.mode == "STANDBY", r, "start")
            return r

        r = start()
        old = r.snapshot[2]
        uart(r, 4)
        r.advance(140)
        new = r.snapshot[2]
        delta = [a for a, (u, v) in enumerate(zip(old, new)) if u != v]
        check(
            delta == [0x800A if i == 24 else 0x8109] and r.info()["antenna"] == 2,
            r,
            "selection",
        )
        r = start()
        check(r.info()["antenna"] == 2, r, "persistent antenna")
        for _ in range(2):
            uart(r, 4)
            r.advance(120)
            if r.info()["antenna"] == 1:
                break
        check(r.info()["antenna"] == 1 and old == r.snapshot[2], r, "antenna restore")
        uart(r, 9)
        r.advance(820)
        a = r.get(100)
        auto = r.snapshot[2]
        check(auto != old, r, "auto")

        def trim():
            uart(r, 6)
            r.advance(100)
            uart(r, 8)
            r.advance(100)
            check(r.info()["manual"] and r.snapshot[2] == auto, r, "trim")

        trim()
        uart(r, 12)
        r.advance(100)
        check(r.m.report()["l"] == auto[a] and r.snapshot[2] == auto, r, "cancel")
        trim()

        def attempt(ptt):
            r.p.port[5] = 0 if ptt else 4096
            r.advance(35)
            uart(r, 9)
            r.advance(40)

        attempt(i == 24)
        check(r.snapshot[2] == auto and r.info()["manual"], r, "wrong mode")
        attempt(i != 24)
        edited = r.snapshot[2]
        check(
            edited[:a] == auto[:a]
            and edited[a + 3 :] == auto[a + 3 :]
            and edited[a] == auto[a] + 1
            and edited[a + 1] == auto[a + 1] + 1,
            r,
            "manual save",
        )
        r = start()
        check(
            r.m.report()["l"] == edited[a]
            and r.m.report()["c"] == edited[a + 1] + 256 * (edited[a + 2] & 3),
            r,
            "manual recall",
        )
        return [
            i,
            catalog()[i]["name"],
            hex(delta[0]),
            hex(a),
            auto[a : a + 3].hex(),
            edited[a : a + 3].hex(),
            r.snapshot[1],
        ]


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[1], "w", newline="") as out:
        w = csv.writer(out)
        w.writerow("id build antenna_byte address automatic manual revision".split())
        tasks = [pool.submit(trial, i) for i in range(len(catalog()))]
        errors = 0
        for i, f in enumerate(tasks):
            try:
                w.writerow(f.result())
                out.flush()
            except Exception as e:
                print(i, repr(e), flush=True)
                errors += 1
        raise SystemExit(errors)
