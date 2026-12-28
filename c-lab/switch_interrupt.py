"""Interrupt strict keyed switching in a disposable replacement pair."""

import csv
import sys
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from peer_trials import Unified, VirtualPA, catalog, new_workspace
from rf_guard import Exciter
from rf_path import PowerTail
from run import SIM
from unicorn import UC_HOOK_MEM_READ
from unified import SPANS


def trial(args, observe=None):
    i, case = args
    name = catalog()[i]["name"]
    with TemporaryDirectory() as td:
        path = Path(td) / "lab"
        new_workspace(path, i)
        timed = observe is not None or "--timed" in sys.argv
        r = Unified(path, strict=True, timed_relays=timed)
        if timed:

            def reject(*args):
                raise AssertionError("Guest read synthetic contact position")

            r.m.u.hook_add(UC_HOOK_MEM_READ, reject, begin=SIM + 384, end=SIM + 387)
        for f, code in ((7140, 1), (7160, 3)):
            s = next(x[-1] for x in SPANS[i] if x[0] <= f <= x[1])
            for bank in range(2):
                for port in range(1, 7):
                    a = (
                        65536
                        + 32768 * bank
                        + (
                            1024 * port + 3 * s
                            if s < 256
                            else 8192 + 2048 * port + 3 * (s - 256)
                        )
                    )
                    r.m.ee[a : a + 3] = bytes([code, code + 2, 0])
        initial = bytes(r.m.ee)
        r.load = complex(50, 0)
        r.frequency(7140)
        r.advance(150)
        r.pa = VirtualPA(name, 8, 0.5, 25, supervised=True)
        r.pa.bridge = True
        r.suppression = Exciter()
        if case == "tail":
            r.rf_tail = PowerTail(12)
        r.peer_board()
        r.advance(60)
        r.panel_press(13)
        r.advance(390)
        r.dual_ptt(1, 1, 2)
        r.advance(80)
        assert r.mode == "TX" and r.pa.output["watts"], (name, r.mode)
        r.frequency(7160)
        first = overlap = trip = None
        peak = 0
        r.rf_monitor.events.clear()
        for k in range(540):
            r.step()
            if observe is not None:
                observe(r)
            ms = (k + 1) / 2
            if r.contacts.pending and first is None:
                first = ms
                assert r.m.lines[5] & 2 and not r.pa.output["watts"]
                if case == "stuck":
                    r.contacts.stuck.update(r.contacts.pending)
                if case == "return":
                    r.suppression.mode = "late_drive"
                if case == "link":
                    r.m.partner = SimpleNamespace(spi=deque(maxlen=1))
                if case in ("watchdog", "brownout"):
                    old = r.contacts
                    if case == "brownout":
                        old.power_off(r.time)
                    old.advance(r.time + 20)
                    r.reset(case)
                    r.advance(65)
                    assert r.mode != "TX" and r.m.lines[5] & 2
                    break
            if r.contacts.pending:
                peak = max(peak, r.rf_tail.watts, r.source_drive)
                if peak > 0.1 and overlap is None:
                    overlap = ms
            if trip is None and r.mode == "FAULT":
                trip = ms
        assert not r.m.report()["permit"] and not r.p.report()["permit"]
        assert r.mode != "TX" and r.m.lines[5] & 2, (i, case, r.mode)
        if case not in ("watchdog", "brownout"):
            assert bytes(r.m.ee) == initial
        if case in ("watchdog", "brownout"):
            peak = None
        final = [r.mode, r.m.report()["fault"], r.p.report()["fault"], r.m.lines[5] & 2]
        other = []
        if timed:
            mismatch = any(
                r.contacts.actual.get(k, False) != v
                for k, v in r.contacts.command.items()
            )
            r.dual_ptt(0, 1, 2)
            r.advance(70)
            r.dual_ptt(1, 1, 2)
            r.advance(70)
            other = [
                int(mismatch),
                r.mode,
                int(bool(r.m.lines[5] & 2)),
                r.pa.output["watts"],
            ]
            assert not r.m.report()["permit"] and not r.p.report()["permit"]
        return [
            name,
            case,
            first,
            overlap,
            round(peak, 4) if peak is not None else None,
            trip,
            *final,
            *other,
        ]


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build case first_pending_ms overlap_ms peak_W fault_ms mode cpu1 cpu2 RF1_mask".split()
            + (
                "mismatch rekey RF1_inhibit watts".split()
                if "--timed" in sys.argv
                else []
            )
        )
        for row in pool.map(
            trial,
            [
                (i, c)
                for i in range(len(catalog()))
                for c in (
                    ("normal", "tail", "return", "stuck")
                    if "--timed" in sys.argv
                    else (
                        "normal",
                        "tail",
                        "return",
                        "stuck",
                        "link",
                        "watchdog",
                        "brownout",
                    )
                )
            ],
        ):
            w.writerow(row)
            f.flush()
