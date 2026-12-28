"""Verify the 37 release labels and offline evidence without SPE packages."""

import csv
import json
import unittest
from pathlib import Path

from calibration import profiles
from flash import catalog
from rf_layout import layout

ROOT = Path(__file__).resolve().parent.parent


def rows(name):
    with (ROOT / name if "/" in name else ROOT / "evidence" / name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class Catalog(unittest.TestCase):
    def test_coverage(self):
        specs = catalog()
        self.assertEqual([s["id"] for s in specs], list(range(37)))
        self.assertEqual(len({s["sha256"] for s in specs}), 34)
        inventory = rows("firmware-index-37.csv")
        self.assertEqual(len(inventory), len(specs))
        for r in inventory:
            s = specs[int(r["id"])]
            self.assertEqual((r["file"], r["sha256"]), (s["name"], s["sha256"]))
            sha = s["images"][0]["sha"]
            self.assertIn(sha, profiles())
            self.assertEqual(
                layout(sha)["bands"],
                10 if s["id"] == 24 else 11 if r["file"].endswith(".pk1") else 12,
            )
        results = rows("core-37.csv")
        self.assertEqual([r["build"] for r in results], [s["name"] for s in specs])
        self.assertEqual(sum(int(r["checkpoints"]) for r in results), 384)

    def test_april(self):
        d = json.loads((ROOT / "evidence/april-comparison.json").read_text())
        self.assertEqual(len(d["boots"]), 8)
        for b in d["boots"]:
            self.assertTrue(b["standby"])
            self.assertFalse(b["cal_writes"] or b["cal_ram_differences"])
        c = rows("april-calibration.csv")
        self.assertEqual(len(c), 73)
        self.assertEqual(sum(r["A_fallback"] != r["E_fallback"] for r in c), 59)
        a, e = rows("april-atu.csv")
        self.assertEqual(a["ordered_path"], e["ordered_path"])
        self.assertEqual(a["transitions"], "625")
        for name in (
            "cat-choices.csv",
            "cat-saves.csv",
            "policy-a.csv",
            "policy-b.csv",
        ):
            data = rows(name)

            def sample(i, data=data):
                return [
                    {k: v for k, v in x.items() if k not in ("id", "file")}
                    for x in data
                    if int(x["id"]) == i
                ]

            self.assertTrue(sample(31))
            self.assertEqual(sample(31), sample(29))

    def test_april_inputs(self):
        for row in rows("april-link.csv"):
            self.assertEqual(row["input1_spi"], "0x840301ff")
            self.assertEqual(row["input2_spi"], "0x880301ff")
        for row in rows("april-radio.csv"):
            explicit = row["arg"] != "0xff"
            early = row["file"].endswith("_A.pk3")
            self.assertEqual(bool(row["poll_hex"]), early and explicit)
            self.assertEqual(row["reply_94"], "18120" if early or not explicit else "0")
        trials = {
            (r["file"].split("_")[-1][0], int(r["clear_ms"])): int(r["first_fault_ms"])
            for r in rows("april-drive.csv")
        }
        self.assertEqual(len(trials), 26)
        self.assertEqual([trials[x, 3] for x in "AE"], [81, 129])

    def test_endpoints(self):
        captures = []
        for name in ("stock", "guest"):
            data = rows(f"c-lab/{name}-routes.csv")
            captures.append(
                [
                    [r[k] for k in ("id", "action", "M20", "M21", "M22")]
                    for r in data
                    if float(r["ms"]) == 625
                ]
            )
        self.assertEqual(len(captures[0]), 185)
        self.assertEqual(*captures)
