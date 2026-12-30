"""Inverse of the recovered 40 m reference detector. No live trim feedback."""

from bisect import bisect_left
from functools import lru_cache
from pathlib import Path
import csv


@lru_cache(None)
def curves():
    with (Path(__file__).resolve().parents[1] / "evidence" / ("meter-37.csv")).open() as f:
        records = {x["build"]: x for x in csv.DictReader(f)}
    with (Path(__file__).resolve().parents[1] / "evidence/meter-stock-only.csv").open() as f:
        records.update({x["build"]: x for x in csv.DictReader(f)})
    return records


def deciwatts(row, a, operate, temp=24):
    raw = ((a * 10000 // 310) ** 2 // 10000) * int(row["coeff"]) // 1000
    if not operate:
        if row["id"] == "24":
            return raw * 110 // 100 * 120 // 100
        return raw * int(row["standby_per_100"]) // 100
    return raw * int(row["rf_pct"]) // 100 * int(row[f"temp_{temp}"]) // 1000


@lru_cache(512)
def table(name, operate, temp):
    row = curves()[name]
    return tuple(deciwatts(row, a, operate, temp) for a in range(1024))


def sample(name, watts, operate, temperature=24):
    # Use measured bins. Never read back a user's modified calibration when
    # synthesizing ADC input, since this would conceal calibration faults.
    t = 24 if temperature < 30 or not operate else min(48, int(temperature) // 2 * 2)
    curve = table(name, operate, t)
    target = 10 * watts
    a = min(1023, bisect_left(curve, target))
    if a and abs(curve[a - 1] - target) < abs(curve[a] - target):
        a -= 1
    return a, curve[a], target > curve[-1]


@lru_cache(None)
def build_for(sha):
    from calibration import profiles

    return next(name for name in profiles()[sha]["names"] if name in curves())
