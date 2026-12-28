"""Check paired results and write a standalone interactive Smith chart."""

import csv, json, sys, statistics as st
from pathlib import Path
from atu_merge import NET, oracle
from atu_trials import F, cases
from atu_confirm import extra
from plant import swr


def save(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)


def main(root, other):
    def read(name):
        with (root / name).open() as f:
            return list(csv.DictReader(f))

    stock = read("stock.csv")
    policies = read("policy.csv")
    held = []
    for k, seed, z in extra():
        data = json.loads((other / (k + ".json")).read_text())
        r = data["stock"]
        if (r["case"], r["seed"], r["R"], r["X"]) != (
            k,
            seed,
            round(z.real, 4),
            round(z.imag, 4),
        ):
            raise ValueError(k)
        held.append(r)
        policies.extend(data["policies"])
    loads = {k: z for k, _, z in [*cases(), *extra()]}
    table = {}
    for r in policies:
        k = r["case"]
        z = loads[k]
        m = table.setdefault(k, {})
        if r["policy"] in m:
            raise ValueError(k)
        score = swr(NET(F, z, *[int(r[i]) for i in ("L", "C", "side")]))
        if (
            not abs(score - float(r["swr"])) <= 0.00000051
            or score < oracle(z)[0] - 1e-9
        ):
            raise ValueError(r)
        m[r["policy"]] = r
    names = set(table["tr-701"])
    if (
        len(names) != 9
        or set(table) != set(loads)
        or any(set(x) != names for x in table.values())
    ):
        raise ValueError("incomplete policies")
    points = {}
    rows = []
    for r in stock + held:
        k = r["case"]
        z = loads[k]
        if r["outcome"] != "state-exit" or int(r["exit_state"]) != 9:
            raise ValueError(k)
        score = swr(NET(F, z, *[int(r[i]) for i in ("L", "C", "side")]))
        if not abs(float(r["final_SWR"]) - score) <= 0.000051:
            raise ValueError(k)
        label = "TR0003" if k.startswith("tr-") else k.rsplit("_", 1)[0]
        g = (z - 50) / (z + 50)
        d = dict(
            case=k,
            load=label,
            seed=int(r["seed"]),
            R=z.real,
            X=z.imag,
            real=g.real,
            imag=g.imag,
            stock=float(r["final_SWR"]),
            sec=float(r["stop_ms"]) / 1000,
            moves=int(r["transitions"]),
            revisits=int(r["transitions"]) + 1 - int(r["states"]),
            best=oracle(z)[0],
            coarse=float(table[k]["coarse"]["swr"]),
            fine=float(table[k]["75-5000"]["swr"]),
        )
        rows.append(d)
        points.setdefault(label, []).append(d)
    if len(rows) != len(loads) or {x["case"] for x in rows} != set(loads):
        raise ValueError("incomplete stock")
    save(root / "followup.csv", held)
    save(
        root / "followup-policy.csv",
        [p for k, _, _ in extra() for p in table[k].values()],
    )
    save(root / "paired.csv", rows)
    summary = []
    for title, group in [
        ("TR0003", rows[:200]),
        ("grid", rows[200:440]),
        ("targeted", rows[440:]),
    ]:
        for policy in ["stock"] + sorted(names):

            def measure(r, field, key, scale=1):
                return (
                    r[field]
                    if policy == "stock"
                    else float(table[r["case"]][policy][key]) / scale
                )

            v = [measure(r, "stock", "swr") for r in group]
            summary.append(
                dict(
                    group=title,
                    policy=policy,
                    count=len(v),
                    pass110=sum(x <= 1.1 for x in v),
                    pass120=sum(x <= 1.2 for x in v),
                    pass150=sum(x <= 1.5 for x in v),
                    mean=round(st.mean(v), 6),
                    worst=max(v),
                    mean_seconds=round(
                        st.mean(measure(r, "sec", "ms", 1000) for r in group), 4
                    ),
                    mean_moves=round(
                        st.mean(measure(r, "moves", "moves") for r in group), 2
                    ),
                )
            )
    save(root / "summary.csv", summary)
    template = (Path(__file__).resolve().parents[1] / "evidence" / ("atu_chart.html")).read_text()
    (root / "chart.html").write_text(
        template.replace("/*DATA*/{}", json.dumps(points)), encoding="utf8"
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
