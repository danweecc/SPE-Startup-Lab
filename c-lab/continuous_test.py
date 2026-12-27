"""Reproducible long sessions on the same pair, with explicit virtual power cycles."""

from unified import Unified, build, new_workspace, catalog, transaction
from cat_compare import response
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from tempfile import TemporaryDirectory
import sys, csv, time


def check(ok, r, what):
    if not ok:
        raise AssertionError((what, r.info(), r.m.screen()[:4]))


def uart(r, key):
    n = len(r.m.tx[1])
    r.send(bytes([85, 85, 85, 1, key, key]))
    r.advance(3)
    pkt = bytes(r.m.tx[1][n:])
    check(pkt[:3] == b"\xaa" * 3, r, ("header", key, pkt[:8]))
    if key == 0x90:
        check(
            len(pkt) == 76 and sum(pkt[4:71]) == int.from_bytes(pkt[71:73], "little"),
            r,
            "status",
        )
    elif key == 0x80:
        check(
            len(pkt) == 371
            and 1 + sum(pkt[8:-2]) == int.from_bytes(pkt[-2:], "little"),
            r,
            "lcd",
        )
    else:
        check(pkt[3:] == bytes([1, key, key]), r, "ack")
    return pkt


def run(task):
    i, loops = task
    with TemporaryDirectory() as td:
        path = Path(td) / "test.db"
        new_workspace(path, i)
        r = Unified(path, True)
        core = r.m
        r.p.rx[1].extend(response("ICOM", 14050))
        r.p.rx[0].extend(response("ICOM", 7100))
        r.advance(120)
        check(
            r.mode == "STANDBY" and r.get(35) == 14050 and r.get(36) == 7100, r, "CAT"
        )
        uart(r, 1)
        r.advance(90)
        check(r.get(108) == 7100 and r.mode == "STANDBY", r, "CAT2")
        uart(r, 1)
        r.advance(95)
        uart(r, 9)
        check(r.mode == "TUNING", r, "start")
        check(not uart(r, 0x80)[8] & 64, r, "TUNE lamp")
        for _ in range(30):
            r.advance(30)
            if r.mode != "TUNING":
                break
        r.advance(80)
        check(r.mode == "STANDBY" and r.snapshot[1] == 1, r, "commit")
        check(uart(r, 0x80)[8] & 64, r, "lamp off")
        a = r.get(100)
        record = r.snapshot[2][a : a + 3]
        for key in (17, 17, 16, 17, 17):
            uart(r, key)
            r.advance(35)
        check(
            r.snapshot[1] == 2 and r.m is core and r.snapshot[2][a : a + 3] == record,
            r,
            "menu save",
        )
        for cycle in range(loops):
            r.frequency(14050)
            r.advance(95)
            check(r.mode == "STANDBY" and r.m.report()["l"] == record[0], r, "recall")
            uart(r, 13)
            r.p.port[5] = 0
            r.advance(10)
            check(r.mode == "TX" and uart(r, 0x90)[11] == 84, r, "TX")
            pins = [r.m.i2c.word(x) for x in (32, 33, 34)]
            r.frequency(7100)
            r.advance(50)
            check(
                r.mode == "HOLD" and pins == [r.m.i2c.word(x) for x in (32, 33, 34)],
                r,
                "interlock",
            )
            r.p.port[5] = 4096
            r.advance(100)
            check(r.mode == "OPERATE" and r.m.report()["band"] == 4, r, "recovery")
            uart(r, 13)
            if cycle % 4 == 0:
                uart(r, 9)
                r.advance(100)
                r.frequency(14250)
                r.advance(125)
                check(r.mode == "STANDBY" and r.snapshot[1] == 2, r, "abort")
            r.m.adc[5] = 75 + cycle % 60
            r.advance(500)
            uart(r, 0x90)
            uart(r, 0x80)
            check(not r.m.report()["fault"] and r.m is core, r, "run")
        r.m.adc[5] = 500
        r.advance(10)
        check(r.mode == "FAULT", r, "trip")
        r.reset()
        r.frequency(14050)
        r.advance(100)
        check(r.mode == "STANDBY" and r.m.report()["l"] == record[0], r, "power cycle")
        uart(r, 10)
        check(r.mode == "OFF" and transaction(path)[1] == 2, r, "shutdown")
        return dict(
            profile=i,
            build=catalog()[i]["name"],
            cycles=loops,
            elapsed_ms=r.time,
            address=hex(a),
            record=record.hex(),
            revision=r.snapshot[1],
        )


if __name__ == "__main__":
    build(watch=True)
    tasks = [(i, int(sys.argv[2])) for i in range(37)]
    with (
        ProcessPoolExecutor(int(sys.argv[3])) as pool,
        open(sys.argv[1], "w", newline="") as out,
    ):
        pending = [pool.submit(run, t) for t in tasks]
        failures = 0
        writer = None
        for i, t in enumerate(pending):
            try:
                row = t.result()
            except Exception as e:
                print(i, repr(e), flush=True)
                failures += 1
                continue
            if not writer:
                writer = csv.DictWriter(out, fieldnames=row)
                writer.writeheader()
            writer.writerow(row)
            out.flush()
        if failures:
            raise SystemExit(failures)
