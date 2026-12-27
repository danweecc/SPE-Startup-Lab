"""Read-only paired firmware ATU trial on a disposable EEPROM."""

import argparse
import csv
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from settings import catalog, SIM, create, defaults, transaction
from settings_lab import Pair

# isort: split
from detector import PROFILES, Detector
from plant import gamma, network
from sweep import Sweep


def trial(args):
    i, khz, z, noise, path = args
    image = transaction(path)[2] if path else defaults(i)
    with tempfile.TemporaryDirectory() as d:
        db = Path(d) / "copy"
        create(db, i, image)
        r = Pair(None, db)
        m = r.m
        m.c.put(SIM + 4, khz)
        for _ in range(220):
            r.step()
        if m.state != "READY" or not m.c.get(SIM + 240):
            raise ValueError("No standby route")
        det = Detector(i + 1, *PROFILES[noise])
        before = m.i2c.decode()
        m.c.put(SIM + 28, 2)
        m.c.put(SIM + 96, 1)
        for tick in range(24000):
            dec = m.i2c.decode()
            if any(dec[k] != before[k] for k in ("filter_index", "ant_mask")):
                raise AssertionError("routing changed")
            g = gamma(network(khz, z, dec["L"], dec["C"], dec["C_IN"]))
            m.adc[:2] = det.sample(10, g, 0.5)
            r.step()
            if m.state == "FAULT" or m.c.get(SIM + 32) == 2:
                break
        else:
            raise RuntimeError("search timeout")
        if m.ee != image or m.changes:
            raise AssertionError("EEPROM modified")
        return [
            i,
            khz,
            z.real,
            z.imag,
            noise,
            before["L"],
            before["C"],
            m.report()["fault"],
            m.c.get(SIM + 32),
            m.c.get(SIM + 80),
            (tick + 1) / 2,
            dec["L"],
            dec["C"],
            dec["C_IN"],
            round((1 + g) / (1 - g), 4),
        ]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--s1p")
    p.add_argument("--workspace", type=Path)
    p.add_argument("--khz", type=int, default=14050)
    p.add_argument("--noise", choices=PROFILES, default="nominal")
    args = p.parse_args()
    if not args.s1p and args.khz != 14050:
        p.error("Supply an S1P file at other frequencies")
    z = Sweep(args.s1p).impedance(args.khz) if args.s1p else complex(82.8145, 27.4115)
    ids = [transaction(args.workspace)[0]] if args.workspace else range(len(catalog()))
    w = csv.writer(sys.stdout, lineterminator="\n")
    w.writerow(
        [
            "id",
            "khz",
            "R",
            "X",
            "noise",
            "stored_L",
            "stored_C",
            "fault",
            "result",
            "samples",
            "ms",
            "L",
            "C",
            "C_IN",
            "SWR",
        ]
    )
    with ProcessPoolExecutor(5) as pool:
        for row in pool.map(
            trial, [(i, args.khz, z, args.noise, args.workspace) for i in ids]
        ):
            w.writerow(row)
