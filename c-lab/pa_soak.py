"""Repeatable PA exercise without physical I/O. Use independent workspace per worker."""

from unified import Unified, Path, catalog, new_workspace, transaction
from virtual_pa import VirtualPA
from continuous_test import uart, check
from tempfile import TemporaryDirectory
from concurrent.futures import ProcessPoolExecutor
import sys, csv, os


def trial(task):
    i, cycles = task
    name = catalog()[i]["name"]
    with TemporaryDirectory() as td:
        path = Path(td) / "pa.db"
        new_workspace(path, i)
        r = Unified(path, True)
        r.frequency(14050)
        r.advance(120)
        uart(r, 9)
        r.advance(780)
        check(r.mode == "STANDBY" and r.snapshot[1] == 1, r, "search")
        image = r.snapshot[2]
        r.pa = VirtualPA(name, 14, 0.4, 25)
        scale = int(os.environ.get("LAB_THERMAL_RATE", "1"))
        if not 1 <= scale <= 100:
            raise ValueError("thermal scale 1..100")
        r.pa.sink.speed = scale
        levels = set()
        peak = 0
        for j in range(cycles):
            r.frequency([14050, 7100, 18100, 28400][j % 4])
            r.load = complex(55 + j % 5, 4 + j % 9)
            if j:
                uart(r, 11)
            r.advance(950)
            check(r.mode == "STANDBY", r, "switch")
            levels.add(r.info()["power"])
            uart(r, 13)
            r.p.port[5] = 0
            r.advance(500)
            out = r.pa.output
            check(
                r.mode == "TX"
                and out["watts"] > 0
                and out["bias"]
                and not r.info()["PA"],
                r,
                "TX",
            )
            peak = max(peak, out["temp"])
            uart(r, 144)
            r.p.port[5] = 4096
            r.advance(100)
            check(r.mode == "OPERATE" and r.pa.output["watts"] == 0, r, "unkey")
            uart(r, 13)
            r.advance(100)
            check(r.mode == "STANDBY" and r.snapshot[2] == image, r, "RX")
            uart(r, 128)
        check(
            transaction(path)[2] == image and len(levels) == (2 if i == 25 else 3),
            r,
            "storage",
        )
        return [
            i,
            name,
            cycles,
            r.time,
            round((r.time - 940) * scale / 1000, 3),
            peak,
            "/".join(sorted(levels)),
        ]


if __name__ == "__main__":
    path, n, workers, *ids = sys.argv[1:]
    with ProcessPoolExecutor(int(workers)) as pool, open(path, "w", newline="") as out:
        w = csv.writer(out)
        w.writerow("id build cycles simulated_ms thermal_seconds peak_C levels".split())
        tasks = [(int(i), int(n)) for i in (ids or range(len(catalog())))]
        futures = [pool.submit(trial, t) for t in tasks]
        errors = 0
        for t, f in zip(tasks, futures):
            try:
                w.writerow(f.result())
                out.flush()
            except Exception as e:
                print(t, repr(e), flush=True)
                errors += 1
        raise SystemExit(errors)
