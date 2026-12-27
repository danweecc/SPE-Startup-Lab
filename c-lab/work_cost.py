"""Account logical character writes and estimated execution work in the WATCH pair."""

from serial_stress import (
    Unified,
    Path,
    new_workspace,
    TemporaryDirectory,
    traffic,
    feed,
    symbols,
    sys,
    csv,
)
from timed_board import Timing


def cost(case):
    with TemporaryDirectory() as td:
        db = Path(td) / "bench"
        new_workspace(db, 7)
        r = Unified(db, True)
        r.frequency(14060)
        r.advance(150)
        traffic(r)
        for m in [r.m, r.p]:
            m.timing = Timing(m)
            m.dispatch.profile()
        m = r.m
        d = m.dispatch
        d.monitor(symbols()["lcd"], "rows", 360000000)
        lcd = m.writes
        seek = m.cmd.get(36, 0)
        work = intr = 0
        for j in range(1000):
            if case != "steady":
                feed(r, j)
            if case == "display" and j % 40 == 0:
                r.put(111, 12)
            if case == "route" and j % 250 == 0:
                r.frequency(7140 if j % 500 == 0 else 14060)
            if case == "tune" and j == 0:
                r.put(111, 9)
            r.step()
            work += d.cost["foreground"]
            intr += sum(d.cost.values()) - d.cost["foreground"]
        assert (
            not r.info()["PA"]
            and not any(r.info()["watchdog"])
            and not r.info()["fault"]
        )
        return dict(
            case=case,
            ms=500,
            rows=d.stats["rows"],
            unconditional=24 * d.stats["rows"],
            sent=m.writes - lcd,
            seeks=m.cmd.get(36, 0) - seek,
            foreground=work,
            irq=intr,
            peak=d.stats["max_instructions"],
            over_budget=d.stats["over_budget"],
            cpu2=r.p.dispatch.clock,
            **{
                k: round(m.timing.stats[k] / 36, 2)
                for k in ("adc_ticks", "i2c_ticks", "spi_ticks", "eeprom_ticks")
            },
        )


if __name__ == "__main__":
    with open(sys.argv[1], "w", newline="") as f:
        for i, k in enumerate(("steady", "traffic", "display", "route", "tune")):
            row = cost(k)
            if not i:
                w = csv.DictWriter(f, fieldnames=list(row))
                w.writeheader()
            w.writerow(row)
            f.flush()
