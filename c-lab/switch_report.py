"""Combine event logs into a per-profile comparison. Last run of each case wins."""

from pathlib import Path
import json, sys, csv
from collections import defaultdict, Counter

base = Path(sys.argv[1])
dest = base / "results"
dest.mkdir(exist_ok=True)


def combine(name, files, trial):
    rows = {}
    for fn in files:
        src = base / (fn + ".jsonl")
        if not src.exists():
            continue
        batch = defaultdict(list)
        for line in src.read_text().splitlines():
            x = json.loads(line)
            batch[x["id"], x[trial]].append(x)
        rows.update(batch)
    data = [r for k in sorted(rows) for r in rows[k]]
    (dest / (name + ".jsonl")).write_text("".join(json.dumps(r) + "\n" for r in data))
    write(name, data)
    return rows


def write(name, data):
    keys = list(
        dict.fromkeys(k for r in data for k in r if k not in ("spi", "changes", "path"))
    )
    with open(dest / (name + ".csv"), "w", newline="") as f:
        w = csv.DictWriter(f, keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(data)


a = combine("release", ["release", "legacy"], "trial")
b = combine("inputs", ["inputs", "legacy-pins", "rx", "warnings", "counter"], "case")
single = {
    int(x["id"]): x
    for x in csv.DictReader((base / "after.csv").open())
    if x["inject"] == "50" and x["extra_ptt"] == "0"
}
summary = []
for i in range(37):
    (x,) = a[i, "repeat"]
    r = dict(
        id=i, build=x["name"], k_on=x["k_on"], rf1_high=x["rf1_high"], k_off=x["k_off"]
    )
    for case in ["repeat", "silent", "post", "long"]:
        (row,) = a[i, case]
        assert row["name"] == r["build"]
        r[case + "_spi_ms"] = next(
            (t for t, k, v in row["spi"] if k == 5 and v == 7100), None
        )
        r[case + "_last_ms"] = row["last"]
    r["single50_spi_ms"] = single[i]["first_7100"]
    for case in (
        "driveidle swridle driveop swrop controlrf drivetx swrtx driverf swrrf".split()
    ):
        (q,) = [p for p in b[i, case] if p["step"] == "held"]
        assert q["build"] == r["build"]
        r[case + "_warning_ms"] = q["first_warning"]
    steps = b[i, "counter"][:-1]
    assert len(steps) == 11
    r["slots"] = " ".join(str(p["slot"]) for p in steps)
    route = [
        (u, v)
        for p in steps[1:]
        for u, v in zip(p["path"], p["path"][1:])
        if u[6:] != v[6:]
    ]
    r["counter_changes"] = len(route)
    r["counter_rf1_low"] = sum(v[1] == 0 for u, v in route)
    r["counter_kout_high"] = sum(v[5] for u, v in route)
    summary.append(r)
write("comparison", summary)
for k in summary[0]:
    vals = [p[k] for p in summary if p[k] != None]
    if k not in ("id", "build"):
        print(k, len(vals), Counter(vals).most_common(3))
