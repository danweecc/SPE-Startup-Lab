"""Compare stock releases with the production dashboard on LAB2 loopback."""
import argparse
import csv
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "simulator"))
from compat_lab import test
from core_matrix import jobs
from flash import stock_catalog


IDENTITIES = {
    37: (25, 15),
    31: (25, 15),
    32: (25, 15),
    33: (25, 15),
    34: (61,),
    35: (61, 62),
    36: (25, 15, 35, 42, 44, 46),
}


def summarize(build, identity, record):
    name = stock_catalog()[build]["name"]
    if (record["build"], record["identity"]) != (name, identity):
        raise ValueError(f"Wrong survey for {name}, identity {identity}")
    result = record["result"]
    pages = result.get("pages", [])
    report = result.get("report", {})
    return dict(
        id=build, file=name, identity=identity, app=report.get("app", ""),
        library=report.get("menus", ""), status=result.get("result", "error"),
        pages=len(pages),
        hidden=" | ".join(p["page"] for p in pages if p["hidden"]),
        differences=" | ".join(p["page"] for p in pages if p["changed"] or p["new"] or p["missing"]),
        error=result.get("error", ""), writes=record["writes"], changed_bytes=record["changed"],
    )


def compare_saves(package, output):
    """Exercise edits only on disposable simulation branches, separate from LAB2."""
    from cat_scan29 import scan
    from core_matrix import jobs
    from policy_scan import probe

    job, = jobs(package)
    if job[0] != 37:
        raise ValueError("Expected 13_02_19_B.pk3")
    for source, target in (("cat-saves", "cat"), ("policy-a", "a"), ("policy-b", "b")):
        with (ROOT / "evidence" / (source + ".csv")).open(encoding="utf8") as f:
            reader = csv.reader(f)
            header = next(reader)
            reference = [row[2:] for row in reader if row[0] == "20"]
        if target == "cat":
            rows = [[str(row[k]) for k in header] for side in (1, 2) for row in scan(job, side)]
        else:
            rows = [[str(x) for x in row] for row in probe(job, bank_b=target == "b")]
        with (output / f"feb19-{target}.csv").open("w", newline="", encoding="utf8") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(header)
            writer.writerows(rows)
        if not rows or [r[2:] for r in rows] != reference:
            raise ValueError(f"{source} differs from July 2019")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Private folder for raw survey results")
    parser.add_argument("output", type=Path, help="Summary CSV")
    parser.add_argument("--library", type=Path, help="Stock firmware directory")
    parser.add_argument("--server", type=Path, help="SPE-dash server with LAB support")
    parser.add_argument("--compare-saves", type=Path, metavar="FEBRUARY_PK3",
                        help="Separately run both CAT inputs and both SET banks on disposable boards")
    args = parser.parse_args()
    if bool(args.library) != bool(args.server):
        parser.error("Supply both --library and --server to run a fresh survey")
    os.environ["SPE_FAST"] = "native"
    if args.server:
        args.directory.mkdir(parents=True, exist_ok=False)
    rows = []
    for build, identities in IDENTITIES.items():
        if args.server:
            name = stock_catalog()[build]["name"]
            package, = args.library.rglob(name)
            job, = jobs(package)
        for identity in identities:
            path = args.directory / f"menu-{build}-{identity}.json"
            if args.server:
                result = test(job, identity, args.server)
                path.write_text(json.dumps(result, indent=1), encoding="utf8")
            rows.append(summarize(build, identity, json.loads(path.read_text(encoding="utf8"))))
    with args.output.open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    if args.compare_saves:
        compare_saves(args.compare_saves, args.output.parent)


if __name__ == "__main__":
    main()
