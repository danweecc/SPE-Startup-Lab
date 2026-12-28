"""Verify captured PMP transactions and export build and phase tables."""

import csv, gzip, json, sys
from pathlib import Path
from collections import Counter
from hashlib import sha256


def verify(folder, run, row):
    stream = gzip.decompress((folder / f"{run}-{row['id']:02}.bus.gz").read_bytes())
    mid = len(stream) // 2
    assert mid == sum(row["ports"].values())
    assert row["peer"] == [[], {}, {}] and row["div"] == [2]
    assert [x[1:] for x in row["cfg"]] == [
        ["0x4", "0x8000"],
        ["0x0", "0x8f20"],
        ["0x10", "0x2d3"],
        ["0x50", "0x1"],
    ]
    assert set(row["commands"]) == set("21 22 24 40 41 42 43 84 90 9c a0 c0 c4".split())
    if row["timed"]:
        assert row["timed"]["early"] == 0 and row["timed"]["accepted"] == mid
    args = []
    counts = Counter()
    spans = []
    writing = False
    for addr, v in zip(stream[:mid], stream[mid:], strict=True):
        if addr == 4:
            args.append(v)
            continue
        assert addr == 5
        counts[f"{v:02x}"] += 1
        if v == 0x24:
            pos = int.from_bytes(bytes(args), "little")
            writing = False
        if v == 0xC0:
            if not writing:
                spans.append([pos, 0])
                writing = True
            spans[-1][1] += 1
        args.clear()
    assert counts == row["commands"]
    assert spans[:2] == [[0, 3200], [3200, 3200]] and spans[2][0] == 0x1C00
    return spans, sha256(stream).hexdigest()


def main(p):
    with (
        (p / "lcd-builds.csv").open("w", newline="") as b,
        (p / "lcd-phases.csv").open("w", newline="") as f,
    ):
        w = csv.writer(b)
        w.writerow(
            "run id firmware pmcon_pc pmmode_pc pmaen_pc pmcon pmmode pmaen pb_div cpu2_pmp_hits font_bytes tx_bytes ram_writes status_reads busy_reads early_writes cmd21 cmd24 cmdC0 cmdC4 cmdB0 stream_sha256".split()
        )
        a = csv.writer(f)
        a.writerow(
            "run id firmware phase duration_ms pmp_writes pmp_reads cmd21 cmd24 cmdC0 cmdC4".split()
        )
        for run in ("reference", "nominal", "stress"):
            records = list(
                map(json.loads, (p / (run + ".jsonl")).read_text().splitlines())
            )
            assert [r["id"] for r in records] == list(range(37))
            for r in records:
                spans, h = verify(p, run, r)
                t = r["timed"]
                pre = [run, r["id"], r["name"]]
                w.writerow(
                    [
                        *pre,
                        *[v[0] for v in r["cfg"][1:]],
                        "0x8F20",
                        "0x02D3",
                        "0x0001",
                        2,
                        0,
                        spans[2][1],
                        sum(r["ports"].values()),
                        r["writes"],
                        r["reads"]["40/5"],
                        t.get("busy", ""),
                        t.get("early", ""),
                        *[
                            r["commands"].get(k, 0)
                            for k in ("21", "24", "c0", "c4", "b0")
                        ],
                        h,
                    ]
                )
                for name, phase in r["phases"].items():
                    a.writerow(
                        [
                            *pre,
                            name,
                            phase["ms"],
                            phase["tx"],
                            phase["reads"],
                            *[
                                phase["commands"].get(k, 0)
                                for k in ("21", "24", "c0", "c4")
                            ],
                        ]
                    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
