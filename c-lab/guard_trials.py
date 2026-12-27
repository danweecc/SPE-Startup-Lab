from rf_guard import Exciter
from serial_stress import (
    Path,
    ProcessPoolExecutor,
    TemporaryDirectory,
    Unified,
    VirtualPA,
    catalog,
    csv,
    new_workspace,
    sys,
    uart,
)
from timed_board import Timing


def trial(params, supervised=False):
    i, mode = params
    with TemporaryDirectory() as td:
        p = Path(td) / "db"
        new_workspace(p, i)
        r = Unified(p, True)
        r.load = 50 + 0j
        r.frequency(14060)
        r.advance(150)
        name = catalog()[i]["name"]
        r.pa = VirtualPA(name, 8, 0.5, 25, supervised=supervised)
        r.pa.bridge = True
        r.suppression = Exciter(mode)
        for cpu in [r.m, r.p]:
            cpu.timing = Timing(cpu)
        r.advance(400)
        uart(r, 13)
        if supervised:
            r.advance(500)
        r.p.port[5] = 0
        r.advance(750)
        assert r.mode == "TX" and r.pa.output["watts"] > 0, (i, mode, r.info())
        r.rf_monitor.events.clear()
        r.frequency(7140)
        trace = []
        for j in range(400):
            r.step()
            state = r.get(130)
            if not trace or trace[-1][0] != state:
                trace.append((state, (j + 1) / 2))
        info = r.info()
        events = r.rf_monitor.events
        row = dict(
            id=i,
            name=name,
            mode=mode,
            trace=" ".join(f"{x}@{t}" for x, t in trace),
            commands=len(events),
            peak=max((e["peak_w"] for e in events), default=None),
            overlap=info["overlap_count"],
            end=r.mode,
            drive=r.pa.drive,
        )
        assert not info["PA"] and not info["overlap_count"] and not r.snapshot[1], row
        if mode == "confirmed":
            assert (
                r.mode == "HOLD"
                and state == 4
                and r.m.state == "READY"
                and events
                and not r.get(96)
            ), row
            r.p.port[5] = 4096
            r.advance(50)
            assert r.mode == "OPERATE" and not r.get(130), (row, r.mode, r.get(130))
        else:
            assert not events and r.mode == "FAULT" and state == 5, row
        if supervised:
            assert r.get(1012) == (1 if mode == "confirmed" else 4)
        return row


if __name__ == "__main__":
    tasks = [
        (7, k)
        for k in ("alc", "slow", "open", "missing", "false_ack", "lost", "late_drive")
    ] + [(i, "confirmed") for i in range(37)]
    from functools import partial

    supervised = sys.argv[2:] == ["supervised"]
    if supervised:
        tasks = [
            (i, k)
            for i in range(37)
            for k in ("confirmed", "open", "missing", "false_ack", "lost", "late_drive")
        ]
    with ProcessPoolExecutor(7) as pool, open(sys.argv[1], "w", newline="") as f:
        for i, row in enumerate(pool.map(partial(trial, supervised=supervised), tasks)):
            if not i:
                writer = csv.DictWriter(f, fieldnames=list(row), lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
            f.flush()
