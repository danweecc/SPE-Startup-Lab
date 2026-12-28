"""Join per-build observations without extrapolating the physical net names."""

import csv
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "hardware"


def load(path):
    with (BASE / path).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def matrix():
    yield "model build filter_bank OC2_store IC_pairs CPU1_release CPU1_normal_max_us CPU1_dropped CPU2_normal_tags selector_mismatches replay_RF0 replay_RG01 AN8_160_warning".split()
    q, sweep, replay, heat = [
        load("rf-study/" + file + ".csv")
        for file in ("queue2", "peersweep", "replay", "peer_heat")
    ]
    for b in load("board-builds.csv"):
        n = b["build"]
        own = [x for x in q if x["build"] == n and x["cpu"] == "1"]

        def change(phase, case, key):
            return int(
                len(
                    {
                        x[key]
                        for x in replay
                        if x["build"] == n and x["case"] == case and x["phase"] == phase
                    }
                )
                > 1
            )

        yield [
            b["model"],
            n,
            "0x21" if n.endswith(".pk1") else "0x22",
            b["OC2_store"],
            b["IC12_IC34"],
            next((x["call"] for x in own if x["tags"] == "0x30"), ""),
            max(int(x["max_us"]) for x in own if x["priority"] == "0"),
            sum(int(x["overflow"]) for x in own),
            " ".join(
                sorted(
                    {
                        t
                        for x in q
                        if x["build"] == n and x["cpu"] == "2" and x["priority"] == "0"
                        for t in x["tags"].split()
                    }
                )
            ),
            sum(x["inhibit"] == "1" for x in sweep if x["build"] == n),
            change("after_key13", "prior", "RF0"),
            change("keyed", "power_flip", "RG01"),
            int(
                any(
                    x["build"] == n
                    and x["AN8"] == "160"
                    and x["AN0"] == "75"
                    and "POSSIBLE MODULE FAULT" in x["display"]
                    for x in heat
                )
            ),
        ]


if __name__ == "__main__":
    with open(sys.argv[1], "w", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(matrix())
