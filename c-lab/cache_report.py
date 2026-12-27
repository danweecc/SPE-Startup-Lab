"""Check cache traces and write one row per original application."""

import csv, sys
from pathlib import Path


def read(root, name):
    with (root / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def main(root):
    data = {}
    for fname in ("edges", "clear", "modes"):
        for r in read(root, fname):
            key = (int(r["id"]), r["mode"], r["phase"])
            assert key not in data
            data[key] = r
    assert len(data) == 37 * 11 + 55 * 4
    inputs = read(root, "inputs")
    assert len(inputs) == 25
    exceptions = {0, 15, 22, 23}
    for r in inputs:
        i = int(r["id"])
        second = r["mode"].startswith("two")
        assert int(r["input"]) == 1 + second and r["prior_band"] == "4"
        assert int(r["held2"]) == (14060 if second else 0)
        assert (
            int(r["held1"])
            == dict(one=14060, clear1=0, two_cold=0, two_warm=14160, two_prior=14160)[
                r["mode"]
            ]
        )
        assert r["final_band"] == ("4" if i in exceptions and int(r["held1"]) else "2")
    with (root / "matrix.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "id build disabled_CIV_TX addressed_CIV_TX kenwood_TX repeat_14060 at_14099 at_14100 clear_14061 cat_ID tx_ID cat_marker tx_marker ptr_cell gate_cell active_cell compare_pc gate_pc set_pc".split()
        )
        for i in range(37):

            def row(phase, mode="boundary"):
                return data[i, mode, phase]

            def band(r):
                return {"4": "20m", "2": "40m"}[r["band"]]

            a, t, r, e, n = [row(p) for p in ["before", "tx", "repeat", "end", "next"]]
            c = row("clear", "clear")
            k = row("tx", "kenwood")
            h = data.get((i, "address", "tx"))
            assert band(a) == "20m" and a["gate"] == "0"
            assert all(
                x["gate"] == "1"
                and x["record"] == a["record"]
                and x["cached"] == a["cached"]
                for x in (t, r, e)
            ), (i, e)
            assert (
                band(t) == band(r) == band(e) == ("20m" if i in exceptions else "40m")
            )
            assert (t["active"] == a["cached"]) == (i in exceptions)
            assert e["cat"] == "14099" and "14099" in e["seen"]
            assert (
                n["cat"] == "14100"
                and n["record"] != a["record"]
                and int(n["cached"]) == int(a["cached"]) + 1
            )
            assert c["record"] == a["record"] and c["active"] == a["active"]
            assert all(
                x["active"] == x["cached"] and band(x) == "20m" and x["gate"] == "0"
                for x in (c, n)
            )
            assert band(k) == ("20m" if h else "40m")
            if h:
                assert band(h) == "20m"
            w.writerow(
                [
                    i,
                    a["build"],
                    band(t),
                    band(h) if h else "unavailable",
                    band(k),
                    band(r),
                    band(e),
                    band(n),
                    band(c),
                    a["cached"],
                    t["active"],
                    a["marker"],
                    t["marker"],
                    *[
                        a[j]
                        for j in "ptr_cell gate_cell active_cell compare_pc gate_pc set_pc".split()
                    ],
                ]
            )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
