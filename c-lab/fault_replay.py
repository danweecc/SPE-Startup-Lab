"""Interrupt a search in each profile. Every reset uses the same persistent workspace."""

from unified import Unified, CombinedServer, Path, new_workspace, transaction, catalog
from continuous_test import uart, check
from tempfile import TemporaryDirectory
from concurrent.futures import ProcessPoolExecutor
import sys, csv


def run(i):
    with TemporaryDirectory() as d:
        path = Path(d) / "fault.db"
        new_workspace(path, i)
        before = transaction(path)[:3]
        r = Unified(path, True)
        server = CombinedServer(0, True)
        try:
            rows = []
            for kind in ["link", "supply", "hot", "protect", "contact"]:
                r.frequency(14050)
                r.advance(110)
                check(r.mode == "STANDBY", r, "before")

                def inject():
                    server.request(
                        r, dict(action="control", command="fault", kind=kind)
                    )

                if kind == "contact":
                    inject()
                uart(r, 9)
                check(r.mode == "TUNING", r, "start")
                r.advance(40)
                if kind != "contact":
                    inject()
                r.advance(200)
                check(
                    r.mode == "FAULT"
                    and not r.info()["PA"]
                    and before == transaction(path)[:3]
                    and bytes(r.m.ee) == before[2],
                    r,
                    kind,
                )
                rows.append(
                    [i, catalog()[i]["name"], kind, r.info()["fault"], r.snapshot[1]]
                )
                r.reset()
            return rows
        finally:
            server.close()


if __name__ == "__main__":
    with ProcessPoolExecutor(8) as pool, open(sys.argv[1], "w", newline="") as out:
        w = csv.writer(out)
        w.writerow("id build injection fault_mask generation".split())
        for rows in pool.map(run, range(len(catalog()))):
            w.writerows(rows)
            out.flush()
