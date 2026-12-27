"""Check that tones and silent intervals never own the foreground loop."""

from check_counter_fit import (
    Unified,
    Path,
    TemporaryDirectory,
    ProcessPoolExecutor,
    response,
    sys,
    csv,
)
from unified import create, IDENT, catalog, defaults
from irq_bench import signal


def trial(i):
    with TemporaryDirectory() as td:
        name = catalog()[i]["name"]
        for enabled in (False, True):
            p = Path(td) / str(int(enabled))
            image = bytearray(defaults(i))
            image[179 if name.endswith("pk1") else 156] = IDENT[name]
            image[1] = (image[1] & ~2) | (2 if enabled else 0)
            create(p, i, bytes(image))
            r = Unified(p, True)
            r.frequency(14100)
            r.advance(150)

            def press(k):
                r.put(111, k)
                r.advance(2)
                assert not r.get(111)

            def report(k):
                r.p.rx[1].extend(response("ICOM", k))
                r.advance(16)
                assert r.get(35) == k, (i, r.get(35), k)

            press(12)
            assert r.get(179) == 2400 * enabled, (i, r.get(179))
            light = r.get(119)
            press(0x83 if light else 0x82)
            assert r.get(119) != light
            report(14101)
            assert r.get(179) == 2400 * enabled
            press(12)
            r.advance(6)
            assert r.get(179) == 0
            press(12)
            r.p.port[5] = 0
            r.advance(6)
            assert r.get(37) == 1
            signal(r, 1)
            r.advance(3)
            assert r.mode == "FAULT" and r.get(179) == 1600, (i, r.mode, r.get(179))
            signal(r, 0)
            report(14102)
            r.advance(65)
            assert r.get(179) == 0
            signal(r, 2)
            r.advance(2)
            signal(r, 0)
            assert r.get(115) == 3 and r.get(179) == 0
            report(14103)
            r.advance(45)
            assert r.get(179) == 1600
            report(14104)
            r.advance(90)
            assert r.get(179) == 0
        return i, "PASS"


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(trial(7))
    else:
        with ProcessPoolExecutor(5) as pool, open(sys.argv[1], "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["id", "clicks_on_off_keys_cat_protection"])
            for row in pool.map(trial, range(37)):
                w.writerow(row)
                f.flush()
