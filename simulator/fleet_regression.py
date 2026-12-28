"""Offline worker shards for the same 37-build regression matrix across hosts."""

import argparse
import csv
import json
import os
import platform
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent / "evidence"


def reference():
    with (HERE / "core-37.csv").open() as f:
        return list(csv.DictReader(f))


def merge(parts):
    refs = reference()
    seen = {}
    total = None
    shards = set()
    for part in parts:
        n, k = part["count"], part["index"]
        if not (0 <= k < n <= len(refs)) or total not in (None, n) or k in shards:
            raise ValueError("invalid, duplicate or inconsistent shard")
        total = n
        shards.add(k)
        for row in part["rows"]:
            i = row["id"]
            if i in seen or i not in range(k, len(refs), n):
                raise ValueError("duplicate or wrongly assigned build")
            ref = refs[i]
            if row["build"] != ref["build"] or row["state"] != ref["state"]:
                raise ValueError("unexpected release or state")
            if any(
                float(row[field]) != float(ref[field])
                for field in ("ms", "spi", "writes", "checkpoints")
            ):
                raise ValueError("counter mismatch")
            seen[i] = dict(row, host=part["host"])
    if len(seen) != len(refs):
        raise ValueError(f"incomplete results ({len(seen)}/{len(refs)})")
    return [seen[i] for i in range(len(refs))]


def run(library, index, count):
    from core_matrix import compare, jobs

    os.environ["SPE_FAST"] = "native"
    refs = reference()
    if not 0 <= index < count <= len(refs):
        raise ValueError("invalid shard")
    rows = []
    for job in jobs(library):
        i = job[0]
        if i % count != index:
            continue
        row = compare((job, 1))
        if row["state"] != refs[i]["state"]:
            raise RuntimeError(job[1])
        rows.append(dict(row, id=i))
        print("PASS", i, job[1], flush=True)
    return {"index": index, "count": count, "host": platform.node(), "rows": rows}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--library", type=Path)
    group.add_argument("--merge", type=Path, nargs="+")
    p.add_argument("--index", type=int, default=0)
    p.add_argument("--count", type=int, default=1)
    a = p.parse_args()
    if a.merge:
        result = merge([json.loads(f.read_text()) for f in a.merge])
        print(
            len(result),
            "releases",
            sum(int(x["checkpoints"]) for x in result),
            "checkpoints",
        )
    else:
        result = run(a.library, a.index, a.count)
    with a.output.open("x", encoding="utf8") as f:
        json.dump(result, f, indent=2)


if __name__ == "__main__":
    main()
