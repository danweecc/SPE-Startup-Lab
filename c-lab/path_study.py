"""Stock traces from bias_probe. Run from c-lab with no hardware."""

import sys, csv, json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import unified
from rf_path import Fixture, predict


def study(r):
    if r["case"] != "control":
        return predict(r)
    result = []
    for mode, stim in [
        ("Connected", "steady"),
        ("Connected", "high"),
        ("Slow radio", "steady"),
        ("Open cable", "steady"),
        ("Connected", "gap"),
        ("Connected", "mismatch"),
    ]:
        result.extend(
            predict(
                r,
                Fixture(
                    cable=mode, drive=65 if mode != "Connected" or stim == "high" else 8
                ),
                stim,
            )
        )
    return result


if __name__ == "__main__":
    rows = [json.loads(x) for x in Path(sys.argv[1]).read_text().splitlines()]
    with ProcessPoolExecutor(3) as pool, open(sys.argv[2], "w", newline="") as f:
        w = None
        for events in pool.map(study, rows):
            if not events:
                continue
            if w is None:
                w = csv.DictWriter(f, list(dict.fromkeys([*events[0], "settled"])))
                w.writeheader()
            w.writerows(events)
            f.flush()
