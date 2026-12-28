"""Register-level CPU2 inputs. No device access or vendor packages."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from dual_trials import Unified, VirtualPA, catalog, new_workspace, uart


def trial(args):
    i, case = args
    name = catalog()[i]["name"]
    large = name.endswith("pk1")
    with TemporaryDirectory() as td:
        path = Path(td) / "isolated.db"
        new_workspace(path, i)
        r = Unified(path, True, strict="--strict" in sys.argv)
        r.frequency(7100)
        r.advance(150)
        r.pa = VirtualPA(name, 8, 0.5, 25, supervised=True)
        r.pa.bridge = True
        r.peer_board()
        r.advance(60)
        cold = r.board_status()["oc1"]
        r.peer_board(temperature=150)
        r.advance(12)
        warm = r.board_status()["oc1"]
        assert cold < warm
        r.peer_board()
        side = 2 if case == "fan" else 1
        if side == 2:
            uart(r, 1)
            r.advance(160)
        uart(r, 13)
        r.advance(350)
        r.dual_ptt(side, 1, 2)
        r.advance(70)
        b = r.board_status()
        assert r.mode == "TX" and b["mask"] == side, (name, case, r.mode, b)
        assert b["period"] == (1439 if large else 899 if i in (9, 11, 20) else 449)
        assert (b["oc2"] == 0) == large
        if case == "fan":
            r.peer_board(tach=15 ^ (1 << (i % 4)))
        elif case == "heat":
            r.peer_board(temperature=225)
        elif case == "module":
            r.peer_board(module=159)
            r.advance(10)
            assert r.mode == "TX"
            r.peer_board(module=160)
        elif case == "supply":
            r.peer_board(supply_alarm=True)
        elif case == "overlap":
            r.dual_ptt(3, 1, 2)
        elif case == "constant":
            r.pa.fixed_an1 = r.p.adc[1]
            held = r.p.adc[1]
        elif case == "stale":
            r.pa.freeze_samples = True
        elif case == "swr":
            r.forced = 2
        else:
            raise ValueError(case)
        first = remote = None
        for j in range(540 if case == "fan" else 100):
            r.step()
            if r.p.lines.get(1, 0) >> 14 & 3 == 3:
                if first is None:
                    first = (j + 1) / 2
            elif first is not None:
                raise AssertionError("release after trip")
            if remote is None and r.mode in ("FAULT", "HOLD"):
                remote = (j + 1) / 2
            assert not r.p.report()["permit"] and not r.m.report()["permit"]
        b = r.board_status()
        if case == "constant":
            assert held == r.p.adc[1] and first is None
        if case == "swr":
            assert not r.p.report()["fault"] and r.get(115) & 2, (name, b, r.p.report())
        trip = (
            case in ("heat", "fan", "stale", "swr")
            or (case == "supply" and large)
            or (case == "module" and i in (4, 5, 10, 27))
        )
        expected = "FAULT" if trip else "HOLD" if case == "overlap" else "TX"
        assert r.mode == expected and b["mask"] == (side if expected == "TX" else 3), (
            name,
            case,
            r.mode,
            b,
        )
        r.dual_ptt(0, 1, 2)
        r.peer_board()
        r.advance(40)
        assert r.board_status()["mask"] == 3 and (not trip or r.mode == "FAULT")
        return [
            name,
            case,
            side,
            cold,
            warm,
            b["period"],
            b["oc1"],
            b["oc2"],
            first,
            remote,
            expected,
            b["cause"],
            b["mask"],
            r.mode,
        ]


if __name__ == "__main__":
    cases = [
        c for c in sys.argv[2:] if c != "--strict"
    ] or "fan heat module supply stale overlap swr".split()
    with ProcessPoolExecutor(6) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build case side cold warm PR3 OC1 OC2 both_inhibited_ms cpu1_hold_or_fault_ms mode cause mask after_clear".split()
        )
        for row in pool.map(
            trial, [(i, c) for i in range(len(catalog())) for c in cases]
        ):
            w.writerow(row)
            f.flush()
