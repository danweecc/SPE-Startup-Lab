"""Compare stock transitions with replacement guest latencies, without firmware."""

import csv
import sys
from collections import Counter
from pathlib import Path

from port_compare import STUDY, H, rows

D = H / "supply-study"


def unique(data, key):
    result = {(r["build"], r[key]): r for r in data}
    if len(result) != len(data):
        raise ValueError("duplicate trial")
    return result


def compare(root=D, guest=STUDY / "candidate-fault.csv"):
    stock = unique(rows(root / "timing.csv"), "case")
    app = unique(rows(guest), "phase")
    if stock.keys() != app.keys() or len(stock) != 222:
        raise ValueError("Require complete paired inputs")
    result = []
    for (name, k), r in stock.items():
        g = app[name, k]
        if r["RF1_pre"] != "0" or g["before_mode"] != "TX" or g["before_permit"] != "0":
            raise ValueError((name, k, "bad initial state"))
        pre = [r[s + "_pre"] for s in ("RF1", "RF0", "RA7", "RG")]
        first = [""] * 4
        for edge in r["edges"].split():
            ms, bits = edge.split(":")
            for j, b in enumerate(bits):
                if pre[j] != b and not first[j]:
                    first[j] = ms
        label = "digital"
        if k == "rail":
            label = "ADC collapse vs injected fault"
        if k == "peer_high":
            label = "armed 2K" if name.endswith("pk1") else "unknown harness"
        result.append(
            [
                name,
                k,
                label,
                *first,
                r["warning_ms"],
                g["peer_fault_ms"],
                g["main_fault_ms"],
                g["zero_ms"],
                r["RF1"],
                g["end_mode"],
                g["end_watts"],
            ]
        )
    return result


def write(root, guest):
    result = compare(root, guest)
    with (root / "comparison.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build case stimulus RF1_ms RF0_ms RA7_ms RG_ms warning_ms guest_peer_ms guest_cpu1_ms guest_zero_ms stock_RF1 guest_end guest_W".split()
        )
        w.writerows(result)
    print(Counter((r[1], r[-3], r[-2]) for r in result))


if __name__ == "__main__":
    write(
        Path(sys.argv[1]) if len(sys.argv) > 1 else D,
        Path(sys.argv[2]) if len(sys.argv) > 2 else STUDY / "candidate-fault.csv",
    )
