"""Compare RF1 and L/C motion with archived stock adjacent-memory observations."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from peer_trials import Unified, VirtualPA, catalog, new_workspace, uart
from rf_guard import Exciter
from unified import SPANS


def trial(args):
    i, mute = args
    name = catalog()[i]["name"]
    with (
        Path(__file__).resolve().parents[1] / "hardware/rf-study/order.csv"
    ).open() as f:
        (stock,) = [
            x
            for x in csv.DictReader(f)
            if x["case"] == "adjacent" and x["build"] == name
        ]
    with TemporaryDirectory() as td:
        path = Path(td) / "lab"
        new_workspace(path, i)
        r = Unified(path, strict=True)
        slots = []
        for f, code in ((7140, 1), (7160, 3)):
            s = next(x[-1] for x in SPANS[i] if x[0] <= f <= x[1])
            slots.append(s)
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
        if mute:
            r.suppression = Exciter()
        r.peer_board()
        r.advance(60)
        uart(r, 13)
        r.advance(390)
        r.dual_ptt(1, 1, 2)
        r.advance(80)
        assert r.mode == "TX" and r.pa.output["watts"], (name, r.mode)
        before = r.contacts.network
        r.frequency(7160)
        edges = {}
        prev = dict(r.contacts.command)
        for k in range(1200):
            r.step()
            ms = (k + 1) / 2
            if r.m.lines[5] & 2:
                edges.setdefault("inhibit", ms)
            if not r.pa.output["watts"]:
                edges.setdefault("zero", ms)
            if prev != r.contacts.command:
                edges["last"] = ms
                prev = dict(r.contacts.command)
            if r.contacts.pending:
                edges.setdefault("motion", ms)
            if "inhibit" in edges and not r.m.lines[5] & 2:
                edges.setdefault("restore", ms)
            if r.contacts.pending and r.source_drive:
                edges.setdefault("input", ms)
            if r.contacts.pending and r.pa.output["watts"]:
                edges.setdefault("risk", ms)
        keyed = r.contacts.network
        mode = r.mode
        fault = r.m.report()["fault"]
        r.dual_ptt(0, 1, 2)
        r.advance(400)
        assert not r.m.report()["permit"] and not r.p.report()["permit"]
        assert bytes(r.m.ee) == initial
        return [
            name,
            mute,
            fault,
            stock["status"],
            stock["signed_gap_us"],
            *slots,
            before,
            keyed,
            r.contacts.network,
            mode,
            *[
                edges.get(k)
                for k in "inhibit zero last motion restore risk input".split()
            ],
        ]


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build mute fault stock_status stock_gap_us slot1 slot2 before keyed released mode RF1_high_ms zero_output_ms last_command_ms pending_ms RF1_low_ms output_overlap_ms input_overlap_ms".split()
        )
        for row in pool.map(
            trial, [(i, m) for i in range(len(catalog())) for m in (False, True)]
        ):
            w.writerow(row)
            f.flush()
