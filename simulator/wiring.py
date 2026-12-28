"""Read-only, per-build virtual pin inventory. No output or direction commands."""

import csv
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

H = Path(__file__).resolve().parent.parent / "hardware"


def read(name):
    with (H / (name + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def selector_2011(bits):
    """Return (power index, series ohms, ideal PV / PS). Only AZ000011."""
    if bits not in range(4):
        raise ValueError("two selector bits required")
    if not bits & 1:
        return 2, 0.0, 1.0
    a, b = (4640, 2870) if bits & 2 else (1330, 8660)
    series = a * b / (a + b)
    return (0 if bits & 2 else 1), series, 3300 / (3300 + series)


@lru_cache(None)
def inventory():
    measurements = defaultdict(set)
    for r in read("io-coverage"):
        if r["observed"] == "candidate":
            continue
        cpu = "CPU1" if r["cpu"] == "M" else "CPU2"
        field = r["resource"].split()
        if r["type"] == "gpio":
            bus, pin, obs = cpu, field[0], field[1]
        elif r["type"] == "expander":
            bus, pin, obs = cpu + " 0x" + field[0], field[1], field[2]
        else:
            continue
        measurements[r["build"], bus, pin].add(obs)
    for r in read("adc-survey"):
        cpu = "CPU1" if r["side"] == "M" else "CPU2"
        measurements[r["build"], cpu, "RB" + r["AN"]].add("AN" + r["AN"])
    result = {}
    for r in read("board-builds"):
        model, n = r["model"], r["build"]
        records = {}
        for item in pads():
            bus = item.get("CPU", item.get("Bus"))
            pad = item.get("Pad", item["Pin"])
            ref = item.get("2011 2K net", item.get("2K reference"))
            family = next(v for k, v in item.items() if k.startswith(model + " ("))
            observed = measurements[n, bus, pad]
            if bus == "CPU2" and pad == "RD1" and r["OC2_store"]:
                observed.add("OC2")
            if bus == "CPU1" and pad == "RG13" and n in thermal():
                observed.add("thermal")
            if bus == "CPU1" and pad == "RA7" and n in pulses():
                observed.add("PTT pulse")
            if (
                bus == "CPU1 0x22"
                and not n.endswith("pk1")
                and pad in ("B2", "B3", "B4", "B5", "B6")
            ):
                observed.add("no assigned filter")
            status = "unknown"
            if n.endswith("pk1") and ref not in ("?", "—", "unassigned", "NC", ""):
                status = "2K reference"
            elif observed:
                status = "firmware only"
            if family == "fixed":
                status = "package"
            if (
                bus == "CPU1 0x22"
                and not n.endswith("pk1")
                and family.startswith("O ")
                and family != "O low"
            ):
                status = "inferred filter"
            key = (
                bus,
                pad if pad.startswith("R") or "0x" in bus else "#" + item["Pin"],
            )
            if key in records:
                raise ValueError(key)
            records[key] = (
                item["Pin"],
                pad,
                ref,
                status,
                family,
                " ".join(sorted(observed)),
            )
        result[n] = records
    return result


@lru_cache(None)
def pads():
    return read("pins") + read("expander-pins")


@lru_cache(None)
def thermal():
    return {
        x["build"]
        for x in read("adc-survey")
        if x["stage"] == "warm" and x["RG13"] == "1"
    }


@lru_cache(None)
def pulses():
    return {
        x["build"]
        for x in read("supply-control")
        if x["stage"] == "ptt" and "RA7=" in x["edges_ms_pin_value_offset"]
    }


if __name__ == "__main__":
    with (H / "wiring.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build bus pin pad net_2011_2K evidence family_activity build_observation".split()
        )
        for n, records in inventory().items():
            for (bus, key), data in records.items():
                w.writerow([n, bus, *data])
