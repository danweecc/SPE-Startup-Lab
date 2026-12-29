from rf_guard import Exciter, scenario
from rf_path import PowerTail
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


class ReturnDuringTravel(Exciter):
    """An acknowledged radio starts driving again after the first command."""

    def step(self, phase, keyed):
        normal = super().step(phase, keyed)
        if keyed and self.rig.rf_monitor.events:
            event = self.rig.rf_monitor.events[0]
            if self.rig.time - event["ms"] >= self.offset:
                return self.requested
        return normal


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
        returning = mode.startswith("return_")
        if returning:
            r.suppression = ReturnDuringTravel()
            r.suppression.rig = r
            r.suppression.offset = float(mode.split("_")[1])
        else:
            r.suppression = scenario(mode)
            if hasattr(r.suppression, "tail_ms"):
                r.rf_tail = PowerTail(r.suppression.tail_ms)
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
        assert not info["PA"] and not r.snapshot[1], row
        if returning:
            assert events and r.mode == "FAULT" and state == 5, row
            row["first"] = events[0]["contact"]
            row["after_return"] = sum(
                e["ms"] > events[0]["ms"] + r.suppression.offset for e in events
            )
            row["travel"] = events[0].get("settled", events[0]["ms"]) - events[0]["ms"]
            return row
        if mode in ("tracked","delayed","pin_only","leak","ignores"):
            row.update(peak_drive=r.suppression.model.peak,ack=int(r.suppression.ack))
            return row
        assert not info["overlap_count"], row
        if mode in ("confirmed","cat"):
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
            assert r.get(1012) == (1 if mode in ("confirmed","cat") else 4)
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
    if sys.argv[2:] == ["matrix"]:
        supervised = True
        tasks = [(i,k) for i in range(37) for k in
                 ("cat","cat_slow","cat_drop","long_tail","alc","open",
                  "missing","false_ack","lost","late_drive")]
    if sys.argv[2:] == ["dynamic"]:
        from rf_guard import RADIOS
        supervised=True
        tasks=[(i,k) for i in range(37) for k in RADIOS]
    if sys.argv[2:] == ["travel"]:
        supervised = True
        tasks = [
            (i, k) for i in range(37) for k in ("return_1", "return_3", "return_7")
        ]
    with ProcessPoolExecutor(7) as pool, open(sys.argv[1], "w", newline="") as f:
        for i, row in enumerate(pool.map(partial(trial, supervised=supervised), tasks)):
            if not i:
                writer = csv.DictWriter(f, fieldnames=list(row), lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
            f.flush()
