"""Choose a verified CPU pair scheduler for the graphical lab on this host."""

import argparse
import hashlib
import json
import os
import platform
import sys
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".native" / "scheduler.json"


def fingerprint():
    import unicorn

    from fast_blocks import LIB

    h = hashlib.sha256()
    for source in (
        LIB,
        HERE / "lab.py",
        HERE / "core_loop.py",
        HERE / "host_scheduler.py",
    ):
        h.update(source.read_bytes())
    return [
        platform.node(),
        platform.machine(),
        sys.version,
        unicorn.__version__,
        h.hexdigest(),
    ]


def choose(row):
    # Default to serial for close calls. Require a repeatable median benefit.
    runs = {}
    for mode in ("reference", "serial", "dual"):
        times = list(map(float, row[mode + "_runs"].split()))
        if len(times) != 3 or not all(0 < t < 600 for t in times):
            raise ValueError("invalid calibration timings")
        runs[mode] = times
    best = min(("serial", "reference"), key=lambda mode: median(runs[mode]))
    wins = sum(a < b for a, b in zip(runs["dual"], runs[best]))
    if wins >= 2 and median(runs["dual"]) * 1.03 <= median(runs[best]):
        return "dual"
    return best


def preferred():
    request = os.getenv("SPE_SCHEDULER", "auto").lower()
    if request in ("reference", "serial", "dual"):
        return request
    if request != "auto":
        raise ValueError("SPE_SCHEDULER must be auto, reference, serial or dual")
    try:
        info = json.loads(CACHE.read_text())
        if info["fingerprint"] == fingerprint():
            return choose(info["trial"])
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        pass
    return "reference"


class PanelScheduler:
    """Own one context while running, release it on pause, error or reset."""

    def __init__(self, mode=None):
        self.mode = preferred() if mode is None else mode
        self.rig = self.context = None

    def attach(self, rig):
        if rig is self.rig:
            return
        self.close()
        if self.mode != "reference" and all(
            c.backend == "native" and c.partner is None for c in (rig.m, rig.p)
        ):
            context = rig.cores(self.mode == "dual")
            context.__enter__()
            self.context = context
        self.rig = rig

    def close(self):
        context = self.context
        self.rig = self.context = None
        if context is not None:
            context.__exit__(None, None, None)


def calibrate(package):
    os.environ["SPE_FAST"] = "native"
    from core_matrix import compare, jobs
    from worker_scaling import EXPECTED

    if not package.is_file() or package.name != "13_08_20_A.pk1":
        raise ValueError("select 13_08_20_A.pk1 for scheduler calibration")
    (job,) = jobs(package)
    row = compare((job, 3))
    if row["state"] != EXPECTED:
        raise RuntimeError("calibration state mismatch")
    mode = choose(row)
    temp = CACHE.with_suffix(f".{os.getpid()}.tmp")
    temp.write_text(
        json.dumps(
            {"fingerprint": fingerprint(), "trial": row, "selected": mode}, indent=2
        )
    )
    temp.replace(CACHE)
    print(json.dumps(row))
    print("Panel scheduler", mode)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    calibrate(parser.parse_args().package)
