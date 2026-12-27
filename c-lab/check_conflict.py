"""Exercise the Unified frequency mux with both sources active."""

from unified import Unified, transaction, new_workspace, Path
from cat_compare import response
from tempfile import TemporaryDirectory
from concurrent.futures import ProcessPoolExecutor
import csv, sys


def trial(i):
    with TemporaryDirectory() as td:
        p = Path(td) / "station"
        new_workspace(p, i)
        r = Unified(p, True)

        def report(k):
            r.p.rx[1].extend(response("ICOM", k))
            r.advance(180)
            assert r.get(35) == k, (i, r.get(35), k)
            return r.get(108)

        r.advance(125)
        rx = report(14060)
        r.frequency(7140)
        other = report(14060)
        r.put(111, 13)
        r.advance(100)
        r.p.port[5] = 0
        keyed = report(21270)
        r.p.port[5] = 4096
        r.frequency(0)
        back = report(21270)
        r.advance(1560)
        expired = r.get(108)
        assert (rx, other, keyed, back, expired) == (14060, 7140, 7140, 21270, 0), (
            i,
            rx,
            other,
            keyed,
            back,
            expired,
        )
        return [i, rx, other, keyed, back, expired]


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "id cat_only counter_present keyed counter_cleared cat_expired".split()
        )
        for row in pool.map(trial, range(37)):
            w.writerow(row)
            f.flush()
