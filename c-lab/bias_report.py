"""Reduce digital observations only. No conversion to contact or RF state."""

from pathlib import Path
import csv, json, sys
from collections import Counter


def changes(edges, i):
    return [b[0] for a, b in zip(edges, edges[1:]) if a[i] != b[i]]


def summary(r, phase):
    p = r["phases"][phase]
    e = p["edges"]
    moves = [b for a, b in zip(e, e[1:]) if a[6:9] != b[6:9]]

    def first(i, v):
        return next((x[0] for x in e if x[i] == v), None)

    result = dict(
        id=r["id"],
        build=r["build"],
        case=r["case"],
        khz=p["khz"],
        first=moves[0][0] if moves else None,
        last=moves[-1][0] if moves else None,
        route_changes=len(moves),
        warning=p["warning"],
        rf1_up=first(1, 1),
        kin_low=first(14, 0),
        kout_low=first(5, 0),
        p0_start=e[0][10],
        p0_end=e[-1][10],
        alc_start=e[0][9],
        alc_end=e[-1][9],
        pin_low=next((x[0] for x in e if x[12] != 3), None),
    )
    # Include every state between first and last routing change.
    window = [x for x in e if moves and moves[0][0] <= x[0] <= moves[-1][0]]
    for i, k in [
        (1, "rf1"),
        (2, "rf0"),
        (3, "ra7"),
        (4, "rg14"),
        (5, "kout"),
        (14, "kin"),
        (9, "alc"),
        (10, "p0"),
        (11, "p1"),
        (12, "pins"),
        (13, "peer_g"),
        (15, "rd7"),
    ]:
        result[k + "_edges"] = " ".join(map(str, changes(e, i)))
        result[k + "_window"] = " ".join(
            str(v) for v in dict.fromkeys(x[i] for x in window)
        )
    return result


def report(d):
    rows = [json.loads(s) for s in (d / "routes.jsonl").read_text().splitlines()]
    assert len(rows) == 185 and len({(r["id"], r["case"]) for r in rows}) == 185
    for r in rows:
        assert [p["khz"] for p in r["phases"]] == [0, 14060, 7140, 7160, -1]
        assert all(len(x) == 16 for p in r["phases"] for x in p["edges"])
        if r["case"] != "control":
            pins = [x[12] for x in r["phases"][3]["edges"]]
            assert (2 if r["case"].startswith("drive") else 1) in pins
            assert (pins[-1] == 3) == r["case"].endswith("pulse")
    out = [
        summary(r, i) for r in rows for i in (2, 3) if i == 3 or r["case"] == "control"
    ]
    with (d / "timing.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, out[0])
        w.writeheader()
        w.writerows(out)
    for k in (7140, 7160):
        ctrl = [x for x in out if x["khz"] == k and x["case"] == "control"]
        print(
            k,
            Counter((x["kin_window"], x["rf1_window"], x["rf0_window"]) for x in ctrl),
        )
        print(
            {
                n: sum(bool(x[n + "_edges"]) for x in ctrl)
                for n in [
                    "kin",
                    "rf1",
                    "rf0",
                    "ra7",
                    "rg14",
                    "kout",
                    "alc",
                    "p0",
                    "p1",
                    "rd7",
                ]
            }
        )
    for kind in ("drive", "swr", "drivepulse", "swrpulse"):
        t = [x for x in out if x["case"] == kind]
        print(
            kind,
            len(t),
            sum(x["warning"] != None for x in t),
            sum(x["first"] != None for x in t),
            sum(x["alc_end"] != 2 for x in t),
        )
    phase_rows = []
    for line in (d / "offsets.jsonl").read_text().splitlines():
        r = json.loads(line)
        phase_rows.append(dict(offset=r["offset"], **summary(r, 2)))
    assert len(phase_rows) == 32
    with (d / "phase.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, phase_rows[0])
        w.writeheader()
        w.writerows(phase_rows)
    template = Path(__file__).with_name("bias_view.html").read_text(encoding="utf8")
    (d / "viewer.html").write_text(
        template.replace("/*ROWS*/[]", json.dumps(rows).replace("<", r"\u003c")),
        encoding="utf8",
    )


if __name__ == "__main__":
    report(Path(sys.argv[1]))
