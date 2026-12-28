"""Register semantics and replayed independent reset evidence."""
import csv
import unittest
from pathlib import Path
from reset_pads import ResetPads


def rows(name):
    path = Path(__file__).resolve().parents[1] / "hardware/p0-study" / (name + ".csv")
    with path.open() as f:
        return list(csv.DictReader(f))


class ResetEvidence(unittest.TestCase):
    def test_floating_and_unknown(self):
        p = ResetPads()
        self.assertEqual(p.f.level(2), "Z")
        p.write(0x86144, 2, 0)
        self.assertEqual(p.f.level(2), "X")
        p.write(0x86168, 2, 4)
        self.assertEqual(p.f.level(2), "H")
        p.write(0x86178, 2, 8)
        self.assertEqual(p.f.level(2), "Z")
        p.write(0x8616c, 2, 12)
        self.assertEqual(p.f.level(2), "L")

    def test_preload(self):
        p = ResetPads()
        p.write(0x86168, 2, 0)
        self.assertEqual(p.f.level(2), "Z")
        p.write(0x86144, 2, 4)
        self.assertEqual(p.f.level(2), "H")
        self.assertEqual(p.b.digital, 0)
        p.write(0x9068, 0xc000, 8)
        self.assertEqual(p.b.digital, 0xc000)

    def test_application_order(self):
        runs = rows("reset-gpio")
        self.assertEqual(len({r["build"] for r in runs}), 37)
        for r in runs:
            for col in ("F_events", "B_events"):
                a, b = r[col].split()
                self.assertTrue(a.endswith("/X") and b.endswith("/H"))
                if col == "F_events":
                    self.assertEqual(int(b.split("/")[0], 16) - int(a.split("/")[0], 16), 4)

    def test_auxiliary(self):
        runs = rows("aux-rail")
        self.assertEqual(len(runs), 24)
        for r in runs:
            self.assertIn(f"{(3<<26) | int(r['AN3']):08x}", r["tags"].split())
            self.assertEqual(r["RF1_mask"], "0")
            self.assertIn({"930": "+12.0", "775": "+10.0", "0": "+ 0.0"}[r["AN3"]]
                          + " Vdc LWR", r["display"])

    def test_interrupted_spi(self):
        runs = rows("spi-cut")
        self.assertEqual(len({(r["build"], r["cpu"], r["edges"]) for r in runs}), 296)
        for r in runs:
            self.assertEqual(int(r["delivered"]), int(r["edges"] == "32"))
            self.assertEqual(r["held"], "FAULT")
            self.assertEqual(float(r["resumed"]), 0)

    def test_independent(self):
        runs = rows("independent")
        self.assertEqual(len({(r["id"], r["cpu"], r["cut"]) for r in runs}), 148)
        for r in runs:
            rollback = r["cut"] == "pending" and r["cpu"] == "1"
            self.assertEqual(r["recovered"], "old" if rollback else "new")
            self.assertEqual((r["mode"], r["transfer"]), ("STANDBY", "0"))

    def test_dirty(self):
        prior = {r["file"]: r for r in rows("refresh")}
        samples = rows("dirty")
        self.assertEqual(len(samples), 37)
        for r in samples:
            self.assertEqual((r["result"], r["over_budget"]), ("PASS", "0"))
            self.assertLess(float(r["retune_ms"]), float(prior[r["file"]]["retune_ms"]))
