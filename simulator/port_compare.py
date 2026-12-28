"""Compare the published paired traces without loading a firmware file."""

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

H = Path(__file__).resolve().parent.parent / "hardware"
STUDY = H / "port-study"
NORMAL = set("boot serial operate captures input2 key control key2 uart".split())


def rows(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def compare(d=STUDY):
    coverage = {
        (r["build"], r["cpu"], r["type"], r["resource"]): r["candidate_phases"]
        for r in rows(H / "io-coverage.csv")
    }
    stock = {(r["build"], r["phase"]): r for r in rows(d / "port-states.csv")}
    stock.update(
        {(r["build"], r["phase"]): r for r in rows(d / "peer/port-states.csv")}
    )
    by_input = defaultdict(list)
    for r in rows(d / "port-sites.csv"):
        by_input[
            r["build"], r["cpu"], "port_read", r["bank"], r["extracted_bits"]
        ].append(r)
    resources = []
    for (n, c, kind, bank, bits), group in sorted(by_input.items()):
        extra = sum(not NORMAL.intersection(r["phases"].split()) for r in group)
        resources.append(
            (
                n,
                c,
                kind,
                bank,
                bits,
                len(group),
                extra,
                coverage.get((n, c, kind, bank), ""),
            )
        )
    for r in rows(d / "vectors.csv"):
        n, c, src = r["build"], r["cpu"], r["source"]
        phases = (
            coverage.get((n, c, "bank", src), "") if src != "Core timer" else "unmapped"
        )
        resources.append((n, c, "vector", src, r["vector"], 1, "", phases))
    faults = []
    for r in rows(d / "candidate-fault.csv"):
        n, k = r["build"], r["phase"]
        if k not in ("drive","swr","rd9","peer_low"):
            continue  # Additional supply trials use the fault comparison timeline.
        result = stock[n, k]
        if stock[n, "key"]["RF1"] != "0" or r["before_mode"] != "TX":
            raise ValueError((n, k, "unkeyed baseline"))
        if k == "peer_low" and stock[n, "peer_high"]["RF1"] != "0":
            raise ValueError((n, k, "peer precondition"))
        cut = result["RF1"] == "1"
        fault = r["end_mode"] == "FAULT"
        faults.append(
            (
                n,
                k,
                result["duration_ms"],
                result["RF1"],
                r["at5_mode"],
                r["end_mode"],
                r["end_watts"],
                r["before_permit"],
                r["end_RF1"],
                int(cut != fault),
            )
        )
    return resources, faults


def save(d):
    resources, faults = compare(d)
    for name, keys, data in [
        (
            "resources",
            "build cpu stock_kind resource mask_or_vector sites outside_baseline candidate_bank_phases",
            resources,
        ),
        (
            "parity",
            "build input ms stock_RF1 guest_5ms guest_end guest_W guest_initial_permit guest_RF1 outcome_diff",
            faults,
        ),
    ]:
        with (d / (name + ".csv")).open("w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(keys.split())
            w.writerows(data)
    print("Different proxy outcomes", Counter(r[1] for r in faults if r[-1]))
    print(
        "No candidate bank observation",
        Counter(
            (r[1], r[4] if r[2] == "port_read" else r[3])
            for r in resources
            if not r[-1]
        ),
    )


if __name__ == "__main__":
    save(Path(sys.argv[1]) if len(sys.argv) > 1 else STUDY)
