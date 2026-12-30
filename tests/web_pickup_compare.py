"""Compare two identical transmissions that differ only after inhibit."""

import csv
from concurrent.futures import ProcessPoolExecutor
import sys
from web_pickup_trials import operating, catalog


def observe(name, ignore):
    lab, send, rig = operating(name)
    send("pickup", delay=2, decay=0, ignore=ignore)
    send(
        "signal",
        port=1,
        ant=1,
        watts=5,
        khz=7140,
        r=50,
        x=0,
        sequence=True,
        enabled=True,
        ptt=True,
    )
    lab.advance(220)
    assert rig.pickup.actual == 5 and rig.pickup.adc and rig.g.frequency_khz
    send("pickup", an4=False, counter=False)
    send("release")
    rows = []
    for ms in range(1, 7):
        lab.advance(1)
        assert rig.g.contacts() == 3
        rows.append(
            [
                name,
                ms,
                rig.pickup.actual,
                rig.pickup.permit,
                *rig.m.adc[:5],
                rig.m.adc[8],
                rig.g.frequency_khz,
                rig.p.adc[2],
                rig.p.lines[1] >> 14 & 3,
                int(bool(rig.m.lines[5] & 2)),
            ]
        )
    return rows


def compare(name):
    quiet = observe(name, False)
    held = observe(name, True)
    assert all(a[4:] == b[4:] for a, b in zip(quiet, held)), name
    assert all(
        a[2:4] == [0, 4] and b[2:4] == [5, 2] for a, b in zip(quiet[2:], held[2:])
    ), name
    return [
        a[:4] + b[2:4] + [int(a[4:] == b[4:])] + a[4:] + b[4:]
        for a, b in zip(quiet, held)
    ]


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    with open(sys.argv[1], "w", newline="") as f, ProcessPoolExecutor(5) as pool:
        w = csv.writer(f, lineterminator="\n")
        fields = (
            "AN0 AN1 AN2 AN3 AN4 AN8 frequency_kHz current_ADC inhibit bias_off".split()
        )
        w.writerow(
            "profile ms quiet_W quiet_permit held_W held_permit same".split()
            + [prefix + k for prefix in ("quiet_", "held_") for k in fields]
        )
        for rows in pool.map(compare, [r["name"] for r in catalog()]):
            w.writerows(rows)
            f.flush()
