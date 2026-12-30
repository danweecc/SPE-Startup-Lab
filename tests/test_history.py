"""Validate published observations without private firmware."""

import unittest
from pathlib import Path

from history_summary import read, summarize


class HistoryTests(unittest.TestCase):
    def test_coverage(self):
        ids = {r["id"]: r["file"] for r in read("firmware-index-37")}
        self.assertEqual(len(ids), 37)
        for suffix, n in [
            ("fields", 2676),
            ("guards", 37),
            ("boots", 183),
            ("drive", 111),
            ("icom", 148),
        ]:
            rows = read("history-" + suffix)
            self.assertEqual(len(rows), n)
            self.assertEqual({r["id"]: r["file"] for r in rows}, ids)
        text, changes = summarize()
        self.assertIn("[13_02_19_B.pk3](PK3-2019.md) | 15 25 | P6 | R6 | 80/166/230 | -1/69 | 1010 | T4 / 10 | 500/250 | Unsurveyed", text)
        self.assertEqual(text, Path("docs/history-timeline.md").read_text())
        self.assertEqual(
            [[str(v) for v in row] for row in changes],
            [list(r.values()) for r in read("history-changes")],
        )

    def test_identity(self):
        boots = read("history-boots")
        self.assertEqual(sum(r["status"] == "Standby" for r in boots), 120)
        for g in read("history-guards"):
            accepted = {
                r["ram_hex"]
                for r in boots
                if r["id"] == g["id"] and r["status"] == "Standby"
            }
            self.assertEqual(len(accepted), 1)
            self.assertNotIn("", accepted)
        self.assertEqual(
            {r["stores"] for r in boots if r["mapped_writes"] != "0"}, {"0x809b=ff>fd"}
        )
        self.assertEqual(len({r["steps"] for r in read("history-guards")}), 8)

    def test_drive(self):
        for g in read("history-guards"):
            arm, gap = int(g["arm"]), int(g["gap"])
            trials = [r for r in read("history-drive") if r["id"] == g["id"]]
            self.assertEqual([int(r["clear_ms"]) for r in trials], [1, gap, gap + 1])
            for r in trials:
                clear = int(r["clear_ms"])
                self.assertEqual(int(r["armed"]), arm)
                self.assertEqual(int(r["gap_timer"]), gap)
                self.assertEqual(
                    int(r["first_fault_ms"]),
                    arm + 1 + (25 + clear if clear > gap else 0),
                )
                self.assertEqual(
                    int(r["resumed_count"]), arm if clear > gap else arm - 25 - clear
                )

    def test_icom(self):
        rows = read("history-icom")
        query = "fefea4e003fd"
        self.assertEqual(len({r["id"] for r in rows if r["menu_max"] != "0"}), 18)
        for r in rows:
            enabled = r["seed"] == "0xa4" and r["menu_max"] != "0"
            self.assertEqual(
                query in r["direct_poll"],
                enabled or (r["id"] == "31" and r["seed"] == "0xa4"),
            )
            self.assertEqual(query in r["paired_poll"], enabled)
            if enabled:
                self.assertEqual((r["first_94"], r["second_A4"]), ("18120", "21200"))

    def test_taurus(self):
        rows = read("taurus-14050") + read("taurus25-14050")
        for case in {(r["model"], r["side0"]) for r in rows}:
            runs = [r for r in rows if (r["model"], r["side0"]) == case]
            self.assertEqual(len({r["package"] for r in runs}), 4)
            self.assertEqual(len({(r["ordered_path"], r["stop_ms"]) for r in runs}), 1)
        second = [r for r in read("taurus25-boundary") if r["identity"] == "62"]
        for r in second:
            self.assertIn(
                "Standby" if r["package"].startswith("29") else "Wrong Firmware",
                r["boot"],
            )
