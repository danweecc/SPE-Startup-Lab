"""Reduce io_coverage.py CSV into firmware-free audit evidence."""

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path


def report(source, dest):
    dest.mkdir(exist_ok=True, parents=True)
    with source.open(newline="", encoding="utf8") as f:
        rows = list(csv.DictReader(f))

    def save(file, fields, data):
        with (dest / file).open("w", newline="", encoding="utf8") as out:
            w = csv.writer(out, lineterminator="\n")
            w.writerow(fields.split())
            w.writerows(data)

    counts = defaultdict(Counter)
    dependencies = defaultdict(lambda: defaultdict(set))
    records = []
    for r in rows:
        build, cpu, kind, key, seen, s, c = (
            r[x]
            for x in "build cpu type resource observed stock_phases candidate_phases".split()
        )
        cpu = {"M": 1, "P": 2}[cpu]
        bucket = counts[build, cpu]
        if kind == "sfr":
            bucket[seen] += 1
        if kind in ("mailbox", "host"):
            idx, action = key.split() if kind == "mailbox" else (key, "host")
            bucket[action] += 1
            deps = dependencies[cpu, int(idx)]
            deps[action].add(build)
            deps[action + "_phases"].update(c.split())
        else:
            records.append((build, cpu, kind, key, seen, s, c))
    save(
        "registers.csv",
        "build cpu type resource observed stock_phases candidate_phases",
        records,
    )
    keys = "stock both candidate read write host".split()
    save(
        "summary.csv",
        "build cpu stock_only shared replacement_only private_reads private_writes host_puts",
        (
            [name, cpu] + [counts[name, cpu][k] for k in keys]
            for name, cpu in sorted(counts)
        ),
    )
    keys2 = ("read", "write", "host")
    save(
        "mailbox.csv",
        "cpu index reads writes host_puts read_phases write_phases host_phases",
        (
            [cpu, i]
            + [len(v[k]) for k in keys2]
            + [" ".join(sorted(v[k + "_phases"])) for k in keys2]
            for (cpu, i), v in sorted(dependencies.items())
        ),
    )


if __name__ == "__main__":
    report(Path(sys.argv[1]), Path(sys.argv[2]))
