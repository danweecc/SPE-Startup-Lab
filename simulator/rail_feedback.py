"""CPU1 PA voltage monitor. Never alters controller memory or trims."""

import csv
import math
from functools import lru_cache
from pathlib import Path


def tenths(adc, gain):
    if not 0 <= adc <= 1023 or not 800 <= gain <= 1200:
        raise ValueError("AN1 or voltage gain out of range")
    return ((adc * 7820 + 5000) // 10000) * gain // 1000


@lru_cache(None)
def locations():
    with (
        Path(__file__).resolve().parent.parent / "hardware/power-study/voltage-check.csv"
    ).open() as f:
        return {row["build"]: row for row in csv.DictReader(f)}


def reading(m, info):
    """Independent observations of the last ADC pair, CPU1 result and loader values."""
    row = locations()[info["files"][0]]

    def word(key):
        return int.from_bytes(m.u.mem_read(int(row[key], 16), 2), "little")

    gain = word("trim_ram") if row["trim_ram"] else 1000
    codes = tuple(m.u.mem_read(int(row["p1_ram"], 16), 3)) if row["p1_ram"] else ()
    adc = word("raw_ram")
    computed = tenths(adc, gain) if adc <= 1023 and 800 <= gain <= 1200 else None
    return dict(
        adc=adc, gain=gain, codes=codes, computed=computed, actual=word("V_ram")
    )


def fit(readings, live):
    """Fit no-load simulator anchors to the unit's indicated tenths, once."""
    gain = live["gain"]
    codes = live["codes"]
    if codes and not 0 <= codes[0] < codes[1] < codes[2] < 255:
        raise ValueError("Wait for startup or check duplicate/unordered P1 codes")
    if len(readings) not in (2, 3) or not all(
        math.isfinite(v) and 0 < v <= 79 and abs(round(v * 10) - v * 10) < 1e-6
        for v in readings
    ):
        raise ValueError("Use positive readings in 0.1 V increments")
    if any(a >= b for a, b in zip(readings, readings[1:])):
        raise ValueError("Supply readings must increase with power level")
    anchors = []
    for v in readings:
        target = round(v * 10)
        choices = [
            n for n in range(1, 1024) if tenths(n, gain) == target and n * 0.0782 <= 79
        ]
        if not choices:
            raise ValueError(f"{v:g} V cannot be represented with this firmware trim")
        # If multiple ADC codes display the same value, use the lowest.
        anchors.append(round(min(choices) * 0.0782, 4))
    if len(anchors) == 2:
        anchors.append(anchors[-1])
    return tuple(anchors), codes


# One 1.3K-FA, OPERATE receive, no RF. LCD indications, not factory codes.
RX_13 = (36.0, 44.1, 50.3)


def is_13(rig, info):
    name = getattr(rig, "package_name", None)
    return (
        name in info["files"] and name.endswith(".pk2")
        if name
        else all(f.endswith(".pk2") for f in info["files"])
    )
