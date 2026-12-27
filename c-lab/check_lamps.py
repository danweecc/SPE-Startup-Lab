"""Compare replacement latch output with stock traces. Disposable boards only."""

from check_tiles import (
    new_workspace,
    Unified,
    Path,
    TemporaryDirectory,
    ProcessPoolExecutor,
    sys,
    csv,
    pulse,
)
import json
from serial_stress import frame


def trial(job):
    i, stock, power = job
    with TemporaryDirectory() as td:
        path = Path(td) / "station"
        new_workspace(path, i)
        r = Unified(path, True)
        r.features_on(1)
        r.frequency(14100)
        r.advance(250)
        bus = r.m.panel_bus

        def expect(mask):
            assert bus.outputs & 252 == mask and r.info()["lamp_bits"] == mask & 248, (
                i,
                r.mode,
                hex(bus.outputs),
                hex(mask),
            )

        def key(k, ms=6):
            r.put(111, k)
            r.advance(ms)

        def tx(on):
            r.p.port[5] = 0 if on else 4096
            r.advance(25)

        expect(252)
        tx(True)
        through = any(k[2] == "F7R" for k in power["events"])
        expect(244 if through else 252)
        tx(False)
        key(17, 100)
        expect(220)
        r.m.tx[1].clear()
        r.m.rx[1].extend(frame(128))
        r.advance(30)
        assert r.m.tx[1][8] & 248 == 216, (i, r.m.tx[1][:10])
        key(12, 80)
        expect(252)
        r.carrier = True
        r.put(106, 1)
        key(9, 1)
        expect(188)
        key(9, 120)
        key(13, 80)
        expect(236)
        tx(True)
        expect(228)
        pulse(r, 3)
        r.advance(5)
        expect(124)
        assert not bus.overrun and not bus.d.early and not r.info()["PA"]
        return (
            i,
            stock["name"],
            through,
            any(k[2] == "BFR" for k in stock["events"]),
            any(k[2] == "7FR" for k in stock["events"]),
            bus.refreshes,
            "PASS",
        )


if __name__ == "__main__":
    traces = [
        list(map(json.loads, Path(f).read_text().splitlines())) for f in sys.argv[1:3]
    ]
    jobs = [(i, a, b) for i, (a, b) in enumerate(zip(*traces, strict=True))]
    from flash import catalog
    if len(jobs) != len(catalog()) or any(
        a["name"] != b["name"] or a["name"] != catalog()[i]["name"]
        for i,a,b in jobs
    ):
        raise ValueError("Supply both traces in full catalogue order")
    if len(sys.argv) == 3:
        print(trial(jobs[7]))
    else:
        with ProcessPoolExecutor(5) as pool, open(sys.argv[3], "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(
                [
                    "id",
                    "name",
                    "standby_tx_request",
                    "stock_tune_observed",
                    "stock_alarm_observed",
                    "idle_refreshes",
                    "replacement_checks",
                ]
            )
            w.writerows(pool.map(trial, jobs))
