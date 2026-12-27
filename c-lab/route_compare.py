"""Fresh replacement guest pairs, independent virtual EEPROM, no physical I/O."""

from unified import Unified, new_workspace, catalog
from virtual_pa import VirtualPA
from continuous_test import uart
from radio_alc import RadioALC
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from tempfile import TemporaryDirectory
import sys, csv


def trial(arg):
    i, case = arg
    with TemporaryDirectory() as td:
        p = Path(td) / "test.db"
        new_workspace(p, i)
        r = Unified(p, True)
        name = catalog()[i]["name"]
        r.load = 50 + 0j
        r.frequency(14060)
        r.advance(150)
        r.pa = VirtualPA(name, 8, 0.5, 25)
        r.pa.bridge = True
        r.advance(400)
        uart(r, 13)
        r.p.port[5] = 0
        r.advance(750)
        assert r.mode == "TX" and r.pa.output["watts"] > 0, (i, case, r.info())
        radio = RadioALC("Slow radio" if case == "slow" else "Connected")
        t = r.time
        r.rf_monitor.events.clear()
        high = 0
        while r.time - t < 1600:
            ms = r.time - t
            if ms == 0:
                r.frequency(7140)
            if ms == 800:
                r.frequency(7160)
            if ms == 850 and case in ("drive", "swr"):
                r.forced = 1 if case == "drive" else 2
                r.apply_pins()
            if ms == 900 and r.forced:
                r.forced = 0
                r.apply_pins()
            if case == "gap":
                r.pa.drive = 0 if 60 <= ms % 800 < 180 else 8
            if case == "slow":
                r.pa.drive = radio.step(0.5, 65, 1, 2, 49)
            r.step()
            high = max(high, r.rf_tail.watts)
            if ms % 100 == 0:
                assert not r.info()["PA"]
        keyed = len(r.rf_monitor.events)
        held = r.mode
        r.p.port[5] = 4096
        r.advance(200)
        events = r.rf_monitor.events
        row = dict(
            id=i,
            build=name,
            case=case,
            keyed=keyed,
            held=held,
            after=r.mode,
            commands=len(events),
            overlap=r.info()["overlap_count"],
            trip=r.get(115),
            slot=r.info()["slot"],
            revision=r.snapshot[1],
            peak=high,
            terminal_drive=r.pa.drive,
        )
        assert keyed == 0 and not row["overlap"] and not row["revision"], row
        if case in ("drive", "swr"):
            assert r.mode == "FAULT" and row["trip"] == (1 if case == "drive" else 2), (
                row
            )
        else:
            assert (
                held == "HOLD"
                and r.mode == "OPERATE"
                and events
                and not r.get(96)
                and row["slot"] == (81 if i == 25 else 61)
            ), row
        return row


if __name__ == "__main__":
    with (
        ProcessPoolExecutor(int(sys.argv[2])) as pool,
        open(sys.argv[1], "w", newline="") as f,
    ):
        w = None
        for row in pool.map(
            trial,
            [
                (i, c)
                for c in ("steady", "gap", "slow", "drive", "swr")
                for i in range(37)
            ],
        ):
            if w is None:
                w = csv.DictWriter(f, row)
                w.writeheader()
            w.writerow(row)
            f.flush()
