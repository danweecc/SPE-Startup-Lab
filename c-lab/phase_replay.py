"""Replay the 20 m to 40 m dwell sweep under concurrent remote traffic."""

from route_compare import (
    Unified,
    new_workspace,
    catalog,
    VirtualPA,
    uart,
    Path,
    TemporaryDirectory,
    ProcessPoolExecutor,
    sys,
    csv,
)
from build import ELFFile, image_file
from functools import lru_cache


@lru_cache(None)
def symbols(side=1):
    with image_file(f"{side}watch").open("rb") as f:
        return {
            x.name: x["st_value"]
            for x in ELFFile(f).get_section_by_name(".symtab").iter_symbols()
        }


def monitor(r):
    for side, m, checks in [
        (
            1,
            r.m,
            {
                "protection_service": 1,
                "spi_read": 1,
                "instruments": 2,
                "remote_key": 1,
                "lcd_flush": 1,
                "live_display": 200,
            },
        ),
        (2, r.p, {"spi_read": 1, "receive": 1}),
    ]:
        for name, n in checks.items():
            m.dispatch.monitor(symbols(side)[name], name, n * 18000)


def trial(arg):
    i, offset = arg
    with TemporaryDirectory() as td:
        p = Path(td) / "lab"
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
        r.advance(750 + offset)
        assert r.mode == "TX" and r.pa.output["watts"] > 0
        monitor(r)
        r.rf_monitor.events.clear()
        r.frequency(7140)
        hold = first = ready = None
        for j in range(2000):
            if j == 1600:
                assert r.mode == "HOLD" and not r.rf_monitor.events
                r.p.port[5] = 4096
            if j % 8 == 0:
                cmd = 128 if j % 16 else 144
                r.send(bytes([85, 85, 85, 1, cmd, cmd]))
            r.step()
            assert not r.m.report()["permit"]
            if hold is None and r.mode == "HOLD":
                hold = (j + 1) / 2
            if first is None and r.rf_monitor.events:
                first = (j - 1599) / 2
            if ready is None and j >= 1600 and r.mode == "OPERATE":
                ready = (j - 1599) / 2
        info = r.info()
        row = dict(
            id=i,
            build=name,
            offset=offset,
            hold_ms=hold,
            first_after_release_ms=first,
            ready_after_release_ms=ready,
            slot=info["slot"],
            overlap=info["overlap_count"],
            commands=len(r.rf_monitor.events),
        )
        for side, m in enumerate((r.m, r.p), 1):
            d = m.dispatch
            for n, period in d.due.values():
                row[f"{side}_{n}_max_ms"] = d.stats[n + "_max"] / 36000
                row[f"{side}_{n}_late"] = d.stats[n + "_late"] + int(
                    m.now - d.last[n] > period
                )
        assert not any(v for k, v in row.items() if k.endswith("_late")), row
        assert (
            first
            and ready
            and not row["overlap"]
            and not r.get(96)
            and not r.snapshot[1]
            and info["slot"] == (80 if i == 25 else 60)
        ), row
        return row


if __name__ == "__main__":
    cases = [
        (i, d)
        for i in ([16, 7] if "--all" not in sys.argv else range(37))
        for d in range(-112, 129, 16)
    ]
    if "--sample" in sys.argv:
        cases.extend((i, 0) for i in range(37) if i not in (7, 16))
    with ProcessPoolExecutor(4) as pool, open(sys.argv[1], "w", newline="") as f:
        for n, row in enumerate(pool.map(trial, cases)):
            if n == 0:
                w = csv.DictWriter(f, fieldnames=list(row))
                w.writeheader()
            w.writerow(row)
            f.flush()
