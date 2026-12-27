"""Kenwood MD negative controls for the replacement CPU1 estimator."""

from check_counter_fit import (
    Unified,
    CombinedServer,
    TemporaryDirectory,
    Path,
    ProcessPoolExecutor,
    response,
    csv,
    sys,
)
from cat_compare import scenarios
from unified import create, IDENT, catalog
from counter_fit import read


def trial(i):
    with TemporaryDirectory() as td:
        path = Path(td) / "radio"
        image = bytearray(list(scenarios(i))[-1][1])
        name = catalog()[i]["name"]
        image[179 if name.endswith("pk1") else 156] = IDENT[name]
        create(path, i, bytes(image))
        r = Unified(path, True)
        r.frequency(14100)
        r.advance(180)
        server = CombinedServer(0, True)
        server.close()
        results = [i]
        for scatter in (False, True):
            server.request(r, dict(action="start_fit", statistical=True))
            for j in range(13):
                ref = (14100, 28500, 50100)[j % 3]
                r.frequency(ref)
                r.clock.offset = 120 * (-1 if j % 2 else 1) if scatter else 0
                r.p.port[5] = 0
                r.p.rx[1].extend((b"MD3;" if j else b"MD2;") + response("KENWOOD", ref))
                r.advance(100)
                r.p.port[5] = 4096
                r.advance(12)
            s = read(r)
            assert s["accepted"] == 12 and s["rejected"] == 1 and s["fine"] is None, (
                i,
                s,
                r.get(35),
            )
            assert s["margin"] > 18 if scatter else s["ppm"] == 0, (i, s)
            results.extend([s["ppm"], s["margin"]])
            r.advance(180)
        return [*results, "PASS"]


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(trial(7))
    else:
        with ProcessPoolExecutor(5) as pool, open(sys.argv[1], "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(
                "id zero_ppm zero_margin scatter_ppm scatter_margin result".split()
            )
            for row in pool.map(trial, range(37)):
                w.writerow(row)
                f.flush()
