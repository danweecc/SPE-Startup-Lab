"""Validate the ATU replay and create offline comparison tables and Smith chart."""

import json, sys
from pathlib import Path
import pandas as pd
import numpy as np
from atu_restart import trials
from rf_network import Network
from plant import swr
from flash import catalog


def main(old, root, sweep):
    r = pd.read_csv(root / "results.csv").set_index("case", verify_integrity=True)
    s = pd.read_csv(old / "paired.csv").set_index("case", verify_integrity=True)
    expected = list(trials(sweep))
    if list(r.index) != [x[0] for x in expected] or list(s.index) != list(
        r.index[:580]
    ):
        raise ValueError("unexpected cases")
    if not r.coarse.loc[s.index].equals(s.coarse):
        raise ValueError("baseline drift")
    for k, f, z, noise, seed, tol in expected:
        net = Network(seed if tol == 0.08 else 701, tol)
        row = r.loc[k]
        if (row.kHz, row.noise, row.seed, row.tolerance) != (f, noise, seed, tol):
            raise ValueError(k)
        for name in (
            "coarse",
            "revised_before_fine",
            "revised",
            "direct",
            "scalar_before_fine",
            "scalar",
        ):
            i, j, side = map(int, row[name + "_code"].split("/"))
            if not (0 <= i < 128 and 0 <= j < 1024 and side in (0, 1)):
                raise ValueError(k)
            if not abs(swr(net(f, z, i, j, side)) - row[name]) <= 5.1e-7:
                raise ValueError((k, name))
    rows = []
    for name, a in [
        ("TR0003", r.iloc[:200]),
        ("grid", r.iloc[200:440]),
        ("targeted", r.iloc[440:580]),
        ("TR bands", r.iloc[580:589]),
        ("stress grid", r.iloc[589:829:2]),
        ("8% grid", r.iloc[590:829:2]),
        ("nine bands", r.iloc[829:]),
    ]:
        for kind in [
            "stock",
            "coarse",
            "revised_before_fine",
            "revised",
            "direct",
            "scalar",
        ]:
            if kind == "stock":
                if not a.index.isin(s.index).all():
                    continue
                part = s.loc[a.index]
                v, ms, moves = part.stock, part.sec * 1000, part.moves
            else:
                v, ms, moves = a[kind], a[kind + "_ms"], a[kind + "_moves"]
            rows.append(
                dict(
                    group=name,
                    method=kind,
                    count=len(v),
                    pass120=sum(v <= 1.2),
                    pass150=sum(v <= 1.5),
                    mean=v.mean(),
                    worst=v.max(),
                    mean_ms=ms.mean(),
                    mean_moves=moves.mean(),
                )
            )
    pd.DataFrame(rows).to_csv(root / "summary.csv", index=False)
    bands = pd.DataFrame(
        [json.loads(p.read_text()) for p in sorted((root / "bands").glob("*.json"))]
    )
    spec = r.iloc[580:589]
    keys = ["kHz", "seed", "noise", "tolerance"]
    if (
        set(bands.build) != {j["name"] for j in catalog()}
        or len(bands) != 37 * len(spec)
        or bands.duplicated(["build", *keys]).any()
    ):
        raise ValueError("build coverage")
    joint = bands.merge(
        spec[keys + ["R", "X", "coarse", "revised", "scalar"]],
        on=keys,
        validate="many_to_one",
    )
    if len(joint) != 333 or not all(
        np.allclose(joint[i + "_x"], joint[i + "_y"], atol=0.000051, rtol=0)
        for i in ("R", "X")
    ):
        raise ValueError("unmatched stimulus")
    joint.drop(columns=["R_x", "X_x"]).rename(columns={"R_y": "R", "X_y": "X"}).to_csv(
        root / "firmware.csv", index=False
    )
    points = {}
    for k, d in s.iterrows():
        row = d.to_dict()
        row.update(r.loc[k, ["revised", "scalar", "revised_ms", "scalar_ms"]].to_dict())
        points.setdefault(row["load"], []).append(row)
    html = (Path(__file__).resolve().parents[1] / "evidence" / ("atu_chart.html")).read_text()
    (root / "chart.html").write_text(
        html.replace("/*DATA*/{}", json.dumps(points, allow_nan=False)), encoding="utf8"
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
