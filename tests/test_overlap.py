"""Firmware-free regression checks on published dual-radio and board evidence."""

import csv
import unittest
from collections import Counter, defaultdict
from pathlib import Path


def rows(name):
    with (
        Path(__file__).parent.parent / "hardware" / "rf-study" / (name + ".csv")
    ).open() as f:
        yield from csv.DictReader(f)


class Overlap(unittest.TestCase):
    def test_arbitration(self):
        for name in ("split", "overlap"):
            tr = defaultdict(list)
            for r in rows(name):
                self.assertNotEqual(r["inhibit"], "0")
                if name == "split" and r["inhibit"] != "3":
                    self.assertEqual(r["inhibit"], r["input"])
                tr[r["build"], r["mode"], r["toggle"], r["lead"], r["skew_us"]].append(
                    r
                )
            self.assertEqual(len(tr), 552)
            for (_, _, toggle, lead, delay), v in tr.items():
                seq = "".join(r["tag16"] for r in v)
                self.assertEqual(
                    seq, ("10" if delay == "250" else "2010") if lead == "2" else "1020"
                )
                if name == "split":
                    self.assertEqual(v[0]["selected"], str(1 + int(toggle)))
                    for phase, expected in [("both", seq[0]), ("remaining", seq[-2])]:
                        self.assertEqual(
                            [r for r in v if r["phase"] == phase][-1]["input"], expected
                        )

    def test_antennas(self):
        for name in ("longso", "longsplit", "oneslot"):
            v = list(rows(name))
            self.assertEqual(len(v), 64)
            self.assertEqual(len({(r["build"], r["quiet"]) for r in v}), 64)
            for r in v:
                self.assertEqual(
                    "SO2R ERROR ANTENNA SELECTION" in r["lcd"], name == "longso"
                )
                if name != "longso":
                    self.assertEqual(r["input"], "2")
                    self.assertEqual(r["RF1"], "0")

    def test_selector(self):
        for name, count, wrong in [("peersweep", 3774, 124), ("zoompeer", 148, 41)]:
            v = list(rows(name))
            self.assertEqual(len(v), count)
            self.assertEqual(sum(r["inhibit"] == "1" for r in v), wrong)
            for r in v:
                self.assertEqual(r["input"], "2")
                self.assertEqual(r["inhibit"], {"": "3", "0": "1", "1": "2"}[r["peer"]])
        for name, wrong in [("modepeer", 8), ("modedelay", 0)]:
            self.assertEqual(
                sum(
                    r["ptt"] == "2" and r["ms"] == "450.0" and r["inhibit"] == "1"
                    for r in rows(name)
                ),
                wrong,
            )

    def test_expander(self):
        words = defaultdict(list)
        for r in rows("byte37"):
            if r["register"] == "18" and r["chip"] == "34":
                words[r["case"], r["build"]].append(int(r["data"]))
        self.assertEqual(
            Counter(tuple(v) for (c, _), v in words.items() if c == "band"),
            {(160, 160, 32, 32): 13, (0, 32): 8, (32,): 7, (32, 32): 3},
        )
        self.assertEqual(
            {n for (c, n), v in words.items() if c == "band" and v[0] == 0},
            {
                n
                for (c, n), v in words.items()
                if c == "rekey" and v == [0, 128, 0, 128]
            },
        )

    def test_aux(self):
        d = defaultdict(list)
        for r in rows("temp37"):
            d[r["build"], r["case"]].append(r)
        self.assertEqual(len(d), 370)
        for c in ("rekey", "band", "drive", "swr"):
            self.assertEqual(
                sum(
                    len({r["RA7"] for r in v}) == 2
                    for (_, case), v in d.items()
                    if case == c
                ),
                14 if c in ("rekey", "band") else 0,
            )
        for n, c in list(d):
            if c == "hot":
                self.assertEqual(
                    [d[n, k][-1]["tach"] for k in ("hot", "loss12", "loss34")],
                    ["31", "28", "19"],
                )
