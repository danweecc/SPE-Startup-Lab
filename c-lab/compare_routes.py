"""End-of-0.5 ms GPIO/expander comparisons, standby only."""

import csv
import os
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from cat_compare import response
from settings import catalog, SIM, create, defaults
from settings_lab import Pair, configured, jobs


def sample(r):
    m, p = r.m, r.p
    return [
        m.lines.get(5, 0) >> 1 & 1,
        p.lines.get(5, 0) & 1,
        m.lines.get(0, 0) >> 7 & 1,
        m.lines.get(6, 0) >> 14 & 1,
        m.i2c.word(32),
        m.i2c.word(33),
        m.i2c.word(34),
    ]


def run(j):
    i = j[0]
    stock = len(j) > 1
    img = bytearray(defaults(i))
    for slot in range(50, 90):
        a = 0x10400 + 3 * slot
        img[a : a + 3] = bytes([slot, slot + 100, 0])
    with tempfile.TemporaryDirectory() as d:
        if stock:
            r = configured(j, True, True)
            r.m.ee[:] = img
            assert r.m.ee == img
            r.advance(2200)
        else:
            path = Path(d) / "a.sqlite"
            create(path, i, bytes(img))
            r = Pair(None, path)
        result = []
        for action in [7140, 7160, 14200, 7140, "ANT"]:
            if action == "ANT":
                if stock:
                    r.press(4, hold=75)
                else:
                    r.m.c.put(SIM + 8, 4)
            elif stock:
                r.send(response("ICOM", action), 1, True)
            else:
                r.p.rx[1].extend(response("ICOM", action))
            last = None
            for k in range(1251):
                cur = sample(r)
                if cur != last or k == 1250:
                    result.append([i, action, k / 2, *cur])
                last = cur
                if k == 150 and action == "ANT" and not stock:
                    r.m.c.put(SIM + 8, 0)
                if stock:
                    r.advance(r.time + 0.5)
                else:
                    r.step()
        return result


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    stock = sys.argv[1] != "-"
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "x", newline="") as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow(
            ["id", "action", "ms", "RF1", "RF0", "RA7", "RG14", "M20", "M21", "M22"]
        )
        for rows in pool.map(
            run, jobs(Path(sys.argv[1])) if stock else [(i,) for i in range(len(catalog()))]
        ):
            w.writerows(rows)
            out.flush()
