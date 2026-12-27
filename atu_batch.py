"""Resumable, deterministic allocation of virtual ATU trials. No network service."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib, json, os, platform
from pathlib import Path
from atu_trials import cases, initialize, stock
from flash import catalog


def allocate(weights):
    if not weights or min(weights) < 1:
        raise ValueError("positive slot weights required")
    loads = [0] * len(weights)
    result = []
    for case in cases():
        i = min(range(len(weights)), key=lambda i: (loads[i] + 1) / weights[i])
        result.append((i, case))
        loads[i] += 1
    return result


def token():
    return hashlib.sha256(
        Path(__file__).with_name("atu_trials.py").read_bytes().replace(b"\r\n", b"\n")
        + catalog()[6]["sha256"].encode()
    ).hexdigest()


def read(directory):
    expected = {x[0]: x for x in cases()}
    for p in directory.glob("*.json"):
        row = json.loads(p.read_text())
        if row["token"] != token() or row["case"] != p.stem:
            raise ValueError(p)
        k, s, z = expected[row["case"]]
        if (row["seed"], row["R"], row["X"]) != (s, round(z.real, 4), round(z.imag, 4)):
            raise ValueError(p)
        yield row


def execute(package, directory, workers, weights, index, prefix, exclude=()):
    if not 0 <= index < len(weights) or workers < 1:
        raise ValueError("invalid index or worker count")
    directory.mkdir(exist_ok=True, parents=True)
    todo = [c for i, c in allocate(weights) if i == index and c[0].startswith(prefix)]
    done = {r["case"] for r in read(directory)}
    todo = [c for c in todo if c[0] not in done and c[0] not in exclude]
    print("pending", len(todo), flush=True)
    if not todo:
        return
    version = token()
    with ProcessPoolExecutor(
        min(workers, len(todo)), initializer=initialize, initargs=(package,)
    ) as pool:
        futures = [pool.submit(stock, c) for c in todo]
        for n, f in enumerate(as_completed(futures), 1):
            row = f.result()
            p = directory / (row["case"] + ".json")
            tmp = p.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_text(
                json.dumps(
                    dict(row, host=platform.node(), token=version), allow_nan=False
                )
            )
            tmp.replace(p)
            if n % 10 == 0 or n == len(todo):
                print(n, len(todo), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("package", type=Path)
    p.add_argument("directory", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--weights", nargs="+", type=int, default=[1])
    p.add_argument("--index", type=int, default=0)
    p.add_argument("--prefix", default="")
    execute(**vars(p.parse_args()))
