"""Regression checks on the published stock traces. No images required."""

import csv
import unittest
from pathlib import Path


class StockTraceTest(unittest.TestCase):
    def test_placement(self):
        base = Path(__file__).parent.parent / "hardware" / "rf-study"
        with (base / "bias-diff.csv").open() as f:
            rows = list(csv.DictReader(f))
        with (base / "fine.csv").open() as f:
            pins = list(csv.DictReader(f))
        for name in ("17_05_11_A.pk1", "16_03_16_A_3s.pk1"):
            for step in ("10", "25", "100"):
                with self.subTest(name=name, step=step):

                    def select(r):
                        return r["build"] == name and r["step_us"] == step

                    a = list(filter(select, rows))
                    b = list(filter(select, pins))

                    def changes(seq):
                        events = []
                        for r in seq:
                            state = [
                                r[k] for k in "RF1 alc P0 KIN KOUT x20 x21 x22".split()
                            ]
                            if not events or events[-1][1] != state:
                                events.append((r["us"], state))
                        return events

                    self.assertEqual(changes(a), changes(b))
                    t = lambda r: int(r["us"])
                    off = next(r for r in a if r["RF1"] == "1")
                    on = next(r for r in a if t(r) > t(off) and r["RF1"] == "0")
                    place = next(r for r in a if r["x21"] == "4612")
                    if name.startswith("17"):
                        self.assertEqual(
                            (
                                off["remaining"],
                                place["remaining"],
                                place["timer_ready"],
                                on["timer_ready"],
                            ),
                            ("100", "57", "0", "1"),
                        )
                        self.assertEqual(t(on) - t(off), 50000)
                        self.assertEqual(
                            t(on) - t(place), 28400 if step == "100" else 28350
                        )
                    else:
                        self.assertEqual(max(int(r["remaining"]) for r in a), 200)
                        self.assertEqual(t(on) - t(off), 155000)
                        self.assertEqual(
                            t(on) - t(place), {"10": 460, "25": 475, "100": 500}[step]
                        )
                        self.assertEqual(
                            (place["timer_ready"], on["waiting"]), ("1", "1")
                        )
                        for k in ("stage1", "stage2", "stage3", "L", "C"):
                            self.assertEqual(off[k], "1")
                            self.assertEqual(place[k], "0")
                        self.assertFalse(
                            any(
                                r["stage3"] == "1" for r in a if 224000 <= t(r) <= t(on)
                            )
                        )
