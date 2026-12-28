"""Build firmware-free evidence tables from local captures."""

import csv
import json
import sys
from collections import Counter, defaultdict
from itertools import groupby, permutations
from pathlib import Path

H = Path(__file__).resolve().parent.parent / "hardware"


def save(name, fields, rows):
    with (H / (name + ".csv")).open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(fields.split())
        w.writerows(rows)


def path(kind, a, b):
    if a == b and kind != "gap":
        return [a]
    low = a & 0xFF00
    if kind == "gap":
        seq = [low, low | (b & 255), b & 255]
    elif kind == "direct":
        seq = [low | (b & 255)]
    elif kind == "overlap":
        s = a + b
        seq = [low | (s & 255), s, (s & 0xFF00) | (b & 255)]
    else:
        raise ValueError(kind)
    return [k for k, _ in groupby([a, *seq, b])]


def words(values):
    return " ".join(f"{x:04X}" for x in values)


def edge(e, i):
    return next((a[0] for a in e if a[i] != e[0][i]), "")


def report(d):
    def read(name):
        with (d / (name + ".jsonl")).open() as f:
            yield from map(json.loads, f)

    kinds = {
        x["build"]: x["kind"] for x in csv.DictReader((H / "route-times.csv").open())
    }
    assert len(kinds) == 37

    def index(source, mode=None):
        items = [x for x in read(source) if mode is None or x["mode"] == mode]
        assert len(items) == 37 and {x["name"] for x in items} == set(kinds), source
        return {x["name"]: x["rows"] for x in items}

    faults = []
    for source in ("rf0", "rfdrive"):
        for n, r in index(source).items():
            for k, v in r.items():
                e = v["edges"]
                faults.append(
                    [
                        n,
                        source,
                        k,
                        edge(e, 1),
                        edge(e, 2),
                        edge(e, 3),
                        *e[0][1:4],
                        *e[-1][1:11],
                        v["warning"][0] if v["warning"] else "",
                    ]
                )
    save(
        "rf0-faults",
        "build run stage RF0_ms RF1_ms RA7_ms initial_RF0 initial_RF1 initial_RA7 RF0 RF1 RA7 RD6 K_OUT peer_RG01 P0 P1 RA6 RG13 warning_ms",
        faults,
    )
    extra = []
    for n, r in index("interlocks").items():
        for k, (e, t, c, lcd) in r.items():
            extra.append(
                [
                    n,
                    k,
                    edge(e, 1),
                    *e[-1][1:],
                    " ".join(f"{a}:{b}" for a, b in t),
                    " ".join(f"{a}:{b}:{v}" for a, b, v in c),
                    lcd[:52],
                ]
            )
    save(
        "rf0-peer",
        "build stage RF0_ms RF0 RF1 RA7 RA6 RG13 P0 P1 peer_RG01 tag_time_code writer_time_offset_level LCD_prefix",
        extra,
    )
    temp = []
    for x in [*read("tcases"), *read("factor"), *read("taurus3")]:
        for k, (e, t, p, lcd, *flags) in x["rows"].items():
            if k == "max" and x["name"].endswith("pk5"):
                k = "half"
            temp.append(
                [
                    x["name"],
                    x["mode"],
                    k,
                    " ".join(f"{a}:{b}" for a, b, _ in t),
                    " ".join(
                        f"{a[0]}:{a[1]}"
                        for i, a in enumerate(e)
                        if not i or a[1] != e[i - 1][1]
                    ),
                    *e[-1][2:],
                    *p,
                    lcd.strip(),
                    *(flags or ["", ""]),
                ]
            )
    save(
        "rf0-thermal",
        "build mode stage time_code time_RF0 RA7 RF1 RG13 RA6 filter P1 OC1 OC2 LCD_bottom qualifier force",
        temp,
    )
    table = [1 << j for j in range(10)] + [0x8080]
    save(
        "filter-pairs",
        "old new direct gap overlap carry",
        (
            [
                words([a]),
                words([b]),
                *(words(path(k, a, b)) for k in ("direct", "gap", "overlap")),
                int(a + b != (a | b)),
            ]
            for a, b in permutations(table, 2)
        ),
    )
    traces = []
    for src, mode in [("routes", "panel"), ("reverse", "reverse")]:
        for x in read(src):
            n = x["name"]
            if x["mode"] != mode or kinds[n] == "decoder":
                continue
            r = x["results"]
            prev = r["base"]["edges"][-1][1]
            for j in range(13):
                v = r["b" + str(j)]
                seq = [prev] + [w for _, p, a, w in v["bus"] if not p and a == 34]
                predicted = path(kinds[n], prev, seq[-1])
                traces.append(
                    [
                        n,
                        mode,
                        j,
                        kinds[n],
                        words(seq),
                        words(predicted),
                        int(seq == predicted),
                    ]
                )
                prev = seq[-1]
    assert len(traces) == 806, len(traces)
    save("filter-observed", "build direction step kind actual predicted match", traces)
    print(
        "Exceptions",
        Counter((a[3], a[4], a[5]) for a in traces if not a[-1]).most_common(8),
    )
    stats = defaultdict(Counter)
    with (d / "coverage37.csv").open() as f:
        for x in csv.DictReader(f):
            stats[x["cpu"], x["type"], x["resource"]][x["observed"]] += 1
    save(
        "io-gaps",
        "cpu type resource both stock_only candidate_only",
        ([*k, v["both"], v["stock"], v["candidate"]] for k, v in sorted(stats.items())),
    )


if __name__ == "__main__":
    report(Path(sys.argv[1]))
