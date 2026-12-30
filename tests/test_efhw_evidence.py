"""Regression checks on the archived EFHW evidence. No firmware images required."""
import csv
import unittest
from collections import Counter
from pathlib import Path

REPORT = Path(__file__).resolve().parents[1] / "hardware/efhw-search"


def read(name):
    with (REPORT / name).open(encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


class SearchEvidence(unittest.TestCase):
    def test_selected_record(self):
        rows = read("../efhw-response/results.csv")
        self.assertEqual(len(rows), 34)
        for row in rows:
            l, c, side = (int(row[k]) for k in ("L", "C", "side"))
            record = bytes.fromhex(row["stored"])
            self.assertEqual(record, bytes((l, c & 255, (side << 6) | (c >> 8))))
            self.assertEqual(row["firstLC"] == f"{l}/{c}/{side}",
                             int(row["first100"]) < int(row["last100"]))
        trace = read("restore.csv")
        self.assertEqual(trace[0]["workL"], "15")
        self.assertEqual(trace[0]["L"], "0")
        self.assertEqual(trace[-1]["SWR"], "1.0196")
        self.assertEqual(trace[-1]["writes"], "3")

    def test_replays(self):
        rows = read("held.csv")
        self.assertEqual({int(r["id"]) for r in rows}, set(range(38)))
        self.assertEqual([float(r["minimum"]) for r in rows if r["final"]=="1.4636"],
                         [1.458089]*3)
        profiles = read("profiles.csv")
        self.assertEqual(Counter(int(r["id"]) for r in profiles), Counter({i:2 for i in range(37)}))
        for r in profiles:
            self.assertEqual(r["completed"], "1")
            self.assertLess(float(r["final"]), float(r["old_final"]))

    def test_matrix(self):
        rows = read("points.csv")
        self.assertEqual(len(rows), 1320)
        self.assertEqual(len({r["MHz"] for r in rows}), 660)
        for a,b in zip(rows[::2],rows[1::2]):
            self.assertEqual((a["engine"], b["engine"]), ("stock","auto"))
            for key in ("MHz","khz","R","X","bare","band_m"):
                self.assertEqual(a[key], b[key])
        for r in rows + read("experiments.csv"):
            done = r["completed"] == "1"
            self.assertEqual(r["usable"]=="1", done and float(r["final"]) <= 1.5)
            if not done and r.get("outcome",r.get("result"))=="fault":
                self.assertEqual(r["writes"],"0")


if __name__ == "__main__":
    unittest.main()
