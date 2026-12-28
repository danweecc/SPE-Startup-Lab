"""Validate local checkpoints and compact host receipts, and score the terminal network."""

import csv, json, sys, argparse, math
from functools import lru_cache
from pathlib import Path
import numpy as np
from atu_trials import F, cases
from atu_batch import read, token
from plant import swr
from rf_network import Network

FIELDS = "case exit_state stop_ms transitions relay_bits final_SWR min_search_SWR L C side outcome states".split()
NET = Network()


@lru_cache(maxsize=1)
def parts():
    return (
        np.array([NET.components(F, i, 0)[0] for i in range(128)])[:, None],
        np.array([NET.components(F, 0, i)[1] for i in range(1024)]),
    )


@lru_cache(maxsize=200)
def oracle(z):
    a, b = parts()
    result = []
    for side, m in enumerate((1 / (1 / (z + a) + b), a + 1 / (1 / z + b))):
        rho = np.abs((m - 50) / (m + 50))
        l, c = map(int, np.unravel_index(rho.argmin(), rho.shape))
        result.append((swr(NET(F, z, l, c, side)), l, c, side))
    return min(result)


def compact(directory):
    return [[r[k] for k in FIELDS] for r in read(directory)]


def received(root):
    rows = {}

    def add(host, values):
        for v in values:
            if len(v) != len(FIELDS) or v[0] in rows:
                raise ValueError(v)
            rows[v[0]] = dict(zip(FIELDS, v), host=host)

    for p in sorted(root.glob("*.json")):
        data = json.loads(p.read_text())
        if isinstance(data, dict):
            if data["token"] != token():
                raise ValueError(p)
            data = data["rows"]
        add(p.stem, data)
    for p in sorted(root.iterdir()):
        if p.is_dir() and any(p.glob("*.json")):
            for r in read(p):
                add(r["host"], [[r[k] for k in FIELDS]])
    keys = {k for k, _, _ in cases()}
    if rows.keys() - keys:
        raise ValueError(rows.keys() - keys)
    return rows


def collect(root):
    rows = received(root)
    keys = {k for k, _, _ in cases()}
    if set(rows) != keys:
        raise ValueError(sorted(keys.symmetric_difference(rows))[:10])
    for key, seed, z in cases():
        x = rows[key]
        point = x["L"], x["C"], x["side"]
        l, c, side = point
        if not (0 <= l < 128 and 0 <= c < 1024 and side in (0, 1)):
            raise ValueError(x)
        score = swr(NET(F, z, *point))
        valid = x["outcome"] == "state-exit" and x["exit_state"] == 9
        if valid and (
            not math.isfinite(x["final_SWR"]) or abs(x["final_SWR"] - score) > 0.000051
        ):
            raise ValueError((score, x))
        best, ol, oc, oside = oracle(z)
        neighbor = min(
            swr(NET(F, z, i, j, side))
            for i in range(max(0, l - 1), min(128, l + 2))
            for j in range(max(0, c - 1), min(1024, c + 2))
        )
        g = (z - 50) / (z + 50)
        yield dict(
            **x,
            seed=seed,
            R=z.real,
            X=z.imag,
            re=g.real,
            im=g.imag,
            bare=swr(z),
            valid=int(valid),
            optimum=best,
            opt_L=ol,
            opt_C=oc,
            opt_side=oside,
            neighbor=neighbor,
            local_min=int(valid and score <= neighbor + 1e-9 and score - best > 0.05),
            revisits=max(0, x["transitions"] + 1 - x["states"]),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--export", type=Path)
    parser.add_argument("--fill", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    root = args.root
    if args.export:
        data = dict(token=token(), rows=compact(root))
        with args.export.open("x") as f:
            json.dump(data, f, allow_nan=False)
        sys.exit()
    if args.fill:
        from atu_batch import execute

        root.mkdir(exist_ok=True, parents=True)
        execute(args.fill, root / "local", args.workers, [1], 0, "", received(root))
    result = list(collect(root))
    with (root / "stock.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=result[0])
        w.writeheader()
        w.writerows(result)
