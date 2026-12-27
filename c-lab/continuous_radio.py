"""Single continuous replacement pair. No network or serial devices."""

import csv, sys, time, os
from pathlib import Path
from unified import Unified, new_workspace, transaction
from continuous_test import check, uart
from virtual_pa import VirtualPA
from cat_compare import response


def run(path, minutes, pace=True):
    path.mkdir(parents=True, exist_ok=True)
    db = path / "radio.sqlite"
    new_workspace(db, 7)
    r = Unified(db, True)
    cpus = (r.m, r.p)
    before = transaction(db)[:3]
    start = time.monotonic()
    epoch = r.time
    maximum = 0

    def advance(ms):
        nonlocal maximum
        while ms:
            n = min(50, ms)
            r.advance(n)
            ms -= n
            if pace:
                lead = (r.time - epoch) / 1000 - (time.monotonic() - start)
                maximum = max(maximum, -lead)
                if lead > 0:
                    time.sleep(lead)

    def cat(f):
        r.p.rx[1].extend(response("ICOM", f))
        r.p.rx[0].extend(response("ICOM", 7100))

    cat(14050)
    advance(120)
    r.pa = VirtualPA(before_name(), 8, 0.4, 25)
    with (path / "progress.csv").open("x", newline="") as out:
        w = csv.writer(out)
        w.writerow(
            "cycle simulated_s elapsed_s khz mode temp_C max_lag_s interrupted_searches revision".split()
        )
        interrupts = 0
        j = 0
        while r.time - epoch < minutes * 60000:
            f = [14050, 7100, 18100, 28400][j % 4]
            r.load = [55 + 4j, 42 - 9j, 65 + 12j, 49 - 5j][j % 4]
            r.pa.cooling = 0.25 + 0.1 * (j % 5)
            cat(f)
            advance(200)
            check(r.mode == "STANDBY" and r.get(108) == f, r, "CAT")
            if j % 10 == 0:
                uart(r, 9)
                check(r.mode == "TUNING", r, "start")
                advance(55)
                r.carrier = False
                advance(125)
                r.carrier = True
                check(
                    r.mode == "STANDBY" and r.snapshot[1] == 0,
                    r,
                    "carrier interruption",
                )
                interrupts += 1
            if j:
                uart(r, 11)
            for _ in range(5):
                cat(f)
                advance(200)
            uart(r, 13)
            r.p.port[5] = 0
            for k in range(10):
                cat(f)
                advance(200)
                check(
                    r.mode == "TX" and r.pa.output["watts"] > 0 and not r.info()["PA"],
                    r,
                    "TX",
                )
                if k % 3 == 0:
                    uart(r, 144)
            r.p.port[5] = 4096
            advance(120)
            check(r.mode == "OPERATE" and r.pa.output["watts"] == 0, r, "unkey")
            uart(r, 13)
            for _ in range(4):
                cat(f)
                advance(200)
            uart(r, 128)
            check(
                (r.m, r.p) == cpus
                and r.mode == "STANDBY"
                and r.snapshot[:3] == before
                and bytes(r.m.ee) == before[2],
                r,
                "persistence",
            )
            j += 1
            w.writerow(
                [
                    j,
                    (r.time - epoch) / 1000,
                    round(time.monotonic() - start, 3),
                    f,
                    r.mode,
                    r.pa.output["temp"],
                    round(maximum, 3),
                    interrupts,
                    r.snapshot[1],
                ]
            )
            out.flush()
            for cpu in cpus:
                for channel in (0, 1):
                    cpu.tx[channel].clear()
            r.contacts.history.clear()
    check(transaction(db)[:3] == before, r, "database")
    (path / "PASS.txt").write_text(
        f"{j} cycles, {interrupts} interruptions, {(r.time - epoch) / 1000} simulated seconds, unchanged EEPROM and no PA grant.\n"
    )


def before_name():
    from unified import catalog

    return catalog()[7]["name"]


if __name__ == "__main__":
    run(Path(sys.argv[1]), float(sys.argv[2]), "--fast" not in sys.argv)
