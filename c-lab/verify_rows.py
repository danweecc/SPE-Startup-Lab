"""Cross-check three independent stock BAND sweeps at the boot power level."""

import sys, csv, collections, pathlib

folder = pathlib.Path(sys.argv[1])
a, b, c = [
    list(csv.DictReader(open(folder / (k + ".csv"))))
    for k in ["bands", "reverse", "low"]
]

assert len(a) == len(b) == len(c) == 37 * 26
with (folder / "verified.csv").open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow("id build input band level nominal observed result".split())
    counts = collections.defaultdict(set)
    for x, y, z in zip(a, b, c):
        assert all(
            x[k] == y[k] == z[k] for k in ["id", "input", "row", "build", "band"]
        )
        i = int(x["id"])
        level = "FULL" if i == 25 else y["level"]
        index = (
            3 * int(x["row"])
            + (int(x["input"]) - 1) * (33 if x["build"].endswith("pk1") else 36)
            + {"LOW": 0, "MID": 1, "FULL": 1, "MAX": 2}[level]
        )
        vals = [int(k["selected"]) for k in (x, y, z)]
        if i == 24:
            assert vals == [40] * 3
            observed = expected = ""
            result = "constant"
        else:

            def normalize(v):
                return 2 if i == 9 and v > 50 else v

            offsets = [
                j
                for j in range(72)
                if [normalize(j + 1), normalize(100 - j), j % 39 + 4] == vals
            ]
            assert len(offsets) == 1, (x, vals, offsets)
            observed = hex(0x8200 + offsets[0])
            expected = hex(0x8200 + index)
            result = "direct" if observed == expected else "shared"
        counts[result].add((i, x["input"], x["band"]))
        w.writerow(
            [i, x["build"], x["input"], x["band"], level, expected, observed, result]
        )
    print({k: len(v) for k, v in counts.items()})
    print(sorted(counts["shared"]))
