import csv
import unittest
from collections import Counter
from pathlib import Path

from switch_report import report
from switch_summary import summary

BASE = Path(__file__).parent.parent / "hardware"
D = BASE / "rf-study"


def rows(name):
    with (D / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


class Audit(unittest.TestCase):
    def test_results(self):
        for path, gen in [("order", summary(D)), ("command-gaps", report(BASE))]:
            self.assertEqual(
                [list(r.values()) for r in rows(path)],
                [[str(v) for v in r] for r in gen],
            )

    def test_adjacent(self):
        a = [r for r in rows("order") if r["case"] == "adjacent"]
        self.assertEqual(
            Counter(r["status"] for r in a),
            {
                "low before write": 7,
                "low at entry": 9,
                "restored after": 17,
                "no later restore": 3,
                "no command": 1,
            },
        )
        b = {r["build"] for r in a if r["status"] == "low before write"}
        self.assertEqual(
            b,
            {
                r["build"]
                for r in rows("rf1-sites")
                if r["role"] == "restore" and len(r["direct_refs"].split()) == 4
            },
        )
        with (BASE / "inhibit-study/routes.csv").open() as f:
            tune = [
                r for r in csv.DictReader(f) if r["phase"] == "tune" and r["RF1"] == "0"
            ]
        self.assertEqual(b, {r["build"] for r in tune})
        self.assertTrue(all(r["KIN"] == r["KOUT"] == "0" for r in tune))

    def test_antenna(self):
        a = [r for r in rows("order") if r["case"] != "adjacent"]
        self.assertEqual(len(a), 703)
        self.assertEqual(
            len({r["build"] for r in a if r["status"] == "low before write"}), 16
        )
        self.assertEqual(sum(r["status"] == "low before write" for r in a), 28)
        b = [r for r in rows("switch-raw") if r["group"] == "manual"]
        self.assertEqual(len({r["build"] for r in b if r["phase"] == "tx6"}), 37)
        self.assertTrue(all(r["RF1"] == "1" for r in b))

    def test_interruptions(self):
        a = rows("relay-lock")
        self.assertEqual(len(a), 204)
        self.assertTrue(
            all(
                r["requested_ticks"] == r["unsafe_ticks"] == r["revision"] == "0"
                for r in a
            )
        )
        self.assertEqual(len({(r["build"], r["action"]) for r in a}), 37 * 4)
