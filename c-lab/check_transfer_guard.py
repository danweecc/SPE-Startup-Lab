"""Validate AUTO pickup trials and replay measured reset inhibits through a hypothetical K3 hold."""

import csv
from math import exp
from pathlib import Path
import sys

from coil_driver import Winding
from hot_transfer import PICKUP_CASES
from reset_hold import ResetHold
from transfer_retention import Transfer


def check(rows):
    expected = {
        (str(i), event, radio)
        for i in range(37)
        for event, cases in PICKUP_CASES.items()
        for radio in cases
    }
    for row in rows:
        event, radio = row["event"], row["radio"]
        key = row["id"], event, radio
        expected.remove(key)
        notice = int(row["notice_bits"])
        edges = int(row["edges"])
        if event == "reset":
            # A reset is a recorded exposure, never credit it as a safe hold.
            assert row["K3_ms"] and row["inhibit_ms"], key
            continue
        if radio in ("blind_pickup", "ignore", "adc_only"):
            assert not edges and row["final_contacts"] == "3" and notice & 1, key
            assert bool(notice & 2) == (radio == "blind_pickup"), key
        elif radio in ("return", "bypass"):
            assert notice & 4 and edges == 6, key
            if radio == "return":
                assert float(row["K15_ms"]) > float(row["RD6_not_high_ms"]) + 18, key
        else:
            assert edges == 6 and row["final_contacts"] == "0", key
            assert float(row["RD6_not_high_ms"]) > float(row["AN4_zero_ms"]), key
            assert (
                max(float(row[v]) for v in ("peak_K3_W", "peak_K15_est_W")) < 0.001
            ), key
            if radio == "recover":
                assert notice == 1 and not int(row["final_notice"]), key
            else:
                assert not notice, key
    assert not expected, expected


def replay(mute, case):
    # Two illustrative alternatives to the measured RD6 waveform. An
    # independent powered latch has its own PTT and upstream RF indications.
    latch = ResetHold()
    relay = Transfer("low", winding=Winding())

    def watts(t):
        if case.endswith("slow"):
            return 10 * exp(-max(0, t - mute - 12) / 3)
        if case == "return":
            return 0 if 20 <= t < 25 else 10
        if case == "source_off" and t >= 20:
            return 0
        return 10

    for n in range(801):
        t = n / 10
        if case.startswith("fixed"):
            held = t < 20
        else:
            quiet = None if case == "unknown" else watts(t) < 0.001
            held = latch.sample(t, ptt=t < 10, quiet=quiet)
        relay.sample(t, "H" if held else "L", 1)
    edge = relay.first(2)
    return [
        None if edge is None else round(edge, 3),
        None if edge is None else round(watts(edge), 8),
    ]


def main(matrix, out):
    if not __debug__:
        raise RuntimeError("Assertions required")
    with Path(matrix).open() as f:
        rows = list(csv.DictReader(f))
    check(rows)
    cache = {}
    with Path(out).open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow("id build case inhibit_ms K3_ms incident_W".split())
        for row in rows:
            if row["event"] != "reset" or row["radio"] != "slow":
                continue
            mute = float(row["inhibit_ms"])
            for case in (
                "fixed_slow",
                "fixed_ignore",
                "latch_slow",
                "latch_ignore",
                "unknown",
                "source_off",
                "return",
            ):
                if (mute, case) not in cache:
                    cache[mute, case] = replay(mute, case)
                writer.writerow(
                    [row["id"], row["build"], case, mute, *cache[mute, case]]
                )


if __name__ == "__main__":
    main(*sys.argv[1:])
