"""Validate published trace outcomes without private applications or a compiler."""

import csv
import unittest
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "hardware" / "peripheral-study"


def read(name):
    with (DATA / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class PeripheralAudit(unittest.TestCase):
    def setUp(self):
        self.names = {r["build"] for r in read("summary")}
        self.assertEqual(len(self.names), 37)

    def matrix(self, name, n):
        rows = read(name)
        self.assertEqual(Counter(r["build"] for r in rows), {b: n for b in self.names})
        return rows

    def test_coverage(self):
        rows = self.matrix("summary", 2)
        records = read("registers")
        counts = Counter(
            (r["build"], r["cpu"], r["observed"]) for r in records if r["type"] == "sfr"
        )
        self.assertEqual(len({(r["build"], r["cpu"]) for r in rows}), 74)
        for r in rows:
            for kind, key in [
                ("stock", "stock_only"),
                ("both", "shared"),
                ("candidate", "replacement_only"),
            ]:
                self.assertEqual(counts[r["build"], r["cpu"], kind], int(r[key]))
            self.assertGreater(int(r["private_reads"]), 0)
        for cpu in "12":
            for field, key in [
                ("reads", "private_reads"),
                ("writes", "private_writes"),
                ("host_puts", "host_puts"),
            ]:
                self.assertEqual(
                    sum(int(r[field]) for r in read("mailbox") if r["cpu"] == cpu),
                    sum(int(r[key]) for r in rows if r["cpu"] == cpu),
                )
        self.assertEqual(
            sum(r["type"] == "mode" and r["resource"] == "TX" for r in records), 37
        )
        self.assertEqual(
            sum(
                r["cpu"] == "2"
                and r["type"] == "bank"
                and r["resource"] == "OC2"
                and r["observed"] == "both"
                for r in records
            ),
            31,
        )

    def test_board(self):
        rows = self.matrix("faults", 7)
        self.assertEqual(
            Counter(r["mode"] for r in rows), {"TX": 64, "FAULT": 158, "HOLD": 37}
        )
        for r in rows:
            self.assertGreater(int(r["warm"]), int(r["cold"]))
            if r["mode"] != "TX":
                self.assertEqual(r["mask"], "3")
                self.assertTrue(r["both_inhibited_ms"])
            if r["mode"] == "FAULT":
                self.assertEqual(r["after_clear"], "FAULT")
            if r["case"] == "swr":
                self.assertEqual(r["cause"], "none")
            if r["case"] == "fan":
                self.assertEqual(r["cause"], "tach loss")

    def test_heartbeat(self):
        for r in self.matrix("link", 6):
            self.assertEqual((r["permit1"], r["permit2"]), ("0", "0"))
            if r["stage"] != "tx":
                self.assertEqual((r["mode"], r["mask"], r["cpu2"]), ("FAULT", "3", "1"))
                self.assertEqual(float(r["watts"]), 0)

    def test_arbitration(self):
        for r in self.matrix("dual", 24):
            if r["case"] in ("conflict", "both", "swap", "stale", "resolved", "tail"):
                self.assertEqual((r["mode"], r["mask"]), ("HOLD", "3"))
            if r["case"] == "stale":
                self.assertGreater(int(r["corrupt"]), 0)
                self.assertEqual(r["observed"], "3")
            if r["case"] == "fresh":
                self.assertEqual((r["mode"], r["mask"]), ("TX", r["side"]))
