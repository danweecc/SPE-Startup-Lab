"""Offline integration of radio transactions with the watch pair."""

from pulse_trials import (
    Path,
    ProcessPoolExecutor,
    TemporaryDirectory,
    Unified,
    VirtualPA,
    catalog,
    csv,
    new_workspace,
    sys,
)
from radio_transaction import MODELS, Radio, Transaction


def trial(task):
    i, name, case = task
    with TemporaryDirectory() as td:
        p = Path(td) / "db"
        new_workspace(p, i)
        build = catalog()[i]["name"]
        r = Unified(p, True)
        r.load = complex(82.8145, 27.4115)
        r.frequency(14050)
        r.advance(180)
        r.pa = VirtualPA(build, 8, 0.5, 25, supervised=True)
        r.pa.bridge = True
        a = Radio(name)
        if case == "preset":
            a.state["tune"] = 10
        old = a.state.copy()
        r.pulse_source = q = Transaction(a)
        r.advance(80)
        if case == "manual":
            a.manual = True
        if case == "reject":
            a.reject = True
        if case == "late":
            a.delay = 160
        from radio_wire import Wire
        wire = Wire(a)
        q.begin()
        event = None
        for t in range(10000):
            if case == "wire" and t == 70:
                wire.feed("second", b"PC0")
                wire.feed("second", b"33;PC;")
            if case == "wire":
                wire.advance(0.5)
            if q.phase == "ready":
                q.launch(r)
            if event is None:
                if case == "pending" and a.pending and a.pending[1:] == ("tx", True):
                    a.online = False
                    event = t
                if case == "loss" and a.keyed:
                    a.online = False
                    event = t
                if case == "takeover" and a.keyed:
                    a.manual = True
                    event = t
                if case == "edit" and a.keyed:
                    a.state["power"] = 33
                    event = t
            if case == "manual" and t == 120:
                a.manual = False
            if event is not None and t == event + 160:
                a.online = True
                a.manual = False
            r.step()
            assert (
                not r.pa.output["bias"] and not r.pa.output["watts"] and r.get(988) == 3
            )
            if q.phase in ("done", "unresolved"):
                break
        r.advance(350)
        if case in ("edit", "wire"):
            old["power"] = 33
        if case == "wire":
            wire.advance(350)
            assert wire.read("second") == b"PC033;" and q.failure == "conflict"
        row = [
            build,
            name,
            case,
            q.phase,
            q.failure,
            r.mode,
            (t + 1) / 2,
            a.starts,
            len(a.log),
            q.overlap,
            int(a.state == old),
            r.snapshot[1],
        ]
        assert (
            q.phase == "done"
            and not a.keyed
            and not r.get(1020)
            and not q.overlap
            and a.state == old
            and bool(r.snapshot[1]) == (case == "normal")
        ), row
        if case in ("pending", "late", "manual", "reject"):
            assert not a.starts, row
        if case in ("loss", "edit", "takeover"):
            assert a.starts == 1, row
        return row


def tasks():
    for name in MODELS:
        for case in (
            "normal",
            "pending",
            "loss",
            "manual",
            "takeover",
            "reject",
            "late",
        ):
            yield 7, name, case
        if name == "TS-590SG":
            yield 7, name, "preset"
        if name in MODELS[:2]:
            yield 7, name, "edit"
    for i in range(37):
        if i != 7:
            for name in MODELS:
                yield i, name, "normal"


if __name__ == "__main__":
    with ProcessPoolExecutor(7) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build model case phase failure mode elapsed_ms starts exchanges overlap settings_ok revision".split()
        )
        for row in pool.map(trial, tasks()):
            w.writerow(row)
            f.flush()
