"""Verify the published menu comparison without firmware or a server."""
import csv
from pathlib import Path
import unittest

EVIDENCE = Path(__file__).resolve().parents[1] / "evidence"


def rows(name, build=None):
    with (EVIDENCE / (name + ".csv")).open(encoding="utf8") as f:
        return [r for r in csv.DictReader(f) if build is None or int(r["id"]) == build]


def observations(name, build):
    return [{k: v for k, v in r.items() if k not in ("id", "file")} for r in rows(name, build)]


class MenuRevisions(unittest.TestCase):
    def test_early_dashboard(self):
        with (EVIDENCE.parent / "hardware/early-2k/dashboard.csv").open(encoding="utf8") as f:
            data = list(csv.DictReader(f))
        self.assertEqual([int(r["id"]) for r in data], list(range(38, 45)))
        for row in data:
            self.assertEqual(row["profile"], "44" if row["id"] == "44" else "24")
            self.assertEqual((row["mode"], row["pages"], row["read_writes"]), ("LCD ONLY", "6", "0"))
            self.assertEqual((row["restore_bytes"], row["equal"], row["cold_trials"]), ("5", "1", "2"))

    def test_early_2k(self):
        with (EVIDENCE.parent / "hardware/early-2k/menus.csv").open(encoding="utf8") as f:
            data = list(csv.DictReader(f))
        self.assertEqual([int(r["id"]) for r in data], list(range(38, 45)))
        for row in data:
            self.assertEqual(row["lab2"], "refused")
            self.assertEqual(row["library"], "17_05_11_A")
            self.assertEqual(row["pages"], "6")
            for field in ("survey_writes", "read_writes", "status_bytes"):
                self.assertEqual(row[field], "0")
            if row["id"] == "44":
                self.assertIn("ANTENNA", row["locked"])
                self.assertEqual(row["survey"], "partial")
                self.assertEqual((row["restored"], row["restore_writes"]), ("0", "0"))
                self.assertFalse(row["cold_match"])
            else:
                self.assertEqual(row["survey"], "safe")
                self.assertFalse(row["locked"])
                self.assertEqual(row["reread_writes"], "0")
                for field in ("restored", "readback_equal", "cold_match"):
                    self.assertEqual(row[field], "1")

    def test_survey_scope(self):
        data = rows("menu-revisions")
        self.assertEqual(len(data), 17)
        self.assertEqual(len({(r["id"], r["identity"]) for r in data}), 17)
        for row in data:
            self.assertEqual((row["writes"], row["changed_bytes"]), ("0", "0"))
            if row["id"] in ("34", "35"):
                self.assertEqual(row["pages"], "0")
                self.assertIn("not in the settings library", row["error"])
            else:
                self.assertEqual((row["status"], row["pages"]), ("safe", "7"))
                self.assertFalse(row["differences"] or row["hidden"])
                self.assertEqual(row["library"], {
                    "37": "29_07_19_A", "31": "29_07_19_A", "32": "13_05_21_A",
                    "33": "13_05_21_A", "36": "08_06_26_A_V3",
                }[row["id"]])

    def test_saves(self):
        for suffix, source, n in (("a", "policy-a", 6), ("b", "policy-b", 6), ("cat", "cat-saves", 86)):
            baseline = observations(source, 20)
            self.assertEqual(len(baseline), n)
            self.assertEqual(observations("feb19-" + suffix, 37), baseline)
            for build in (31, 32, 33):
                self.assertEqual(observations(source, build), baseline)
            if suffix != "cat":
                may = observations(source, 3)
                self.assertEqual([r["screen"] for r in baseline], [r["screen"] for r in may])
                self.assertNotEqual([r["delta"] for r in baseline], [r["delta"] for r in may])

    def test_cat_choices(self):
        for build in (34, 35, 36):
            self.assertEqual(observations("cat-saves", build), observations("cat-saves", 2))
            self.assertEqual(len(rows("cat-choices", build)), 24)
            self.assertEqual(len(rows("cat-choices", 8 if build == 36 else 6)), 44)
