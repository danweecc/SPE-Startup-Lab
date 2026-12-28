"""Offline consistency checks for original traces and replacement negative controls."""

import csv
import unittest
from collections import Counter
from pathlib import Path

from t6963 import SAP1024B


def data(name):
    with (
        Path(__file__).resolve().parents[1] / "hardware/p0-study" / (name + ".csv")
    ).open() as f:
        return list(csv.DictReader(f))


class Study(unittest.TestCase):
    def test_windows(self):
        rows = data("timeouts")
        self.assertEqual(len(rows), 111)
        for r in rows:
            old = r["build"] == "17_05_11_A.pk1"
            self.assertEqual(int(r["cutoff"]), 21 if r["build"].endswith("pk1") else 26)
            self.assertEqual(int(r["reload"]), 42 if old else 47)
            failure = r["resume_after_ms"] == "0" or (
                r["resume_after_ms"] == "4000" and not old
            )
            self.assertEqual(int(r["unique_high_writes"]), 0 if failure else 3)
            if failure:
                self.assertEqual(int(r["decrements"]), 80)
                self.assertEqual(
                    float(r["last_retry"]) - float(r["first_retry"]),
                    79 * int(r["reload"]),
                )
                states = {
                    int(a): float(b)
                    for a, b in (s.split("@") for s in r["states"].split())
                }
                self.assertEqual(states[10] - states[13], 3001)
                self.assertEqual(float(r["cleared_ms"]) - states[10], 1)

    def test_drive(self):
        stock = {x["build"]: x for x in data("seed")}
        rows = data("drive")
        self.assertEqual(len(rows), 37)
        for row in rows:
            s = stock[row["build"]]
            self.assertEqual(row["manual_P0"], s["manual_entry"])
            self.assertEqual(row["tune_P0"], s["standby_tune"])
            self.assertEqual(row["tune_mode"], "TUNING")
            for phase in ("exit", "cancel"):
                self.assertEqual(row["initial_P0"], row[phase + "_P0"])
            for phase in ("manual", "tune", "exit", "cancel"):
                self.assertEqual(row["initial_P1"], row[phase + "_P1"])

    def test_resets(self):
        resets = data("single-reset")
        self.assertEqual(
            Counter(r["build"] for r in resets), {x["build"]: 6 for x in data("seed")}
        )
        for r in resets:
            self.assertEqual(float(r["resumed_peak"]), 0)
            self.assertNotEqual(r["held"], "TX")
            self.assertLessEqual(float(r["both_masked_ms"]), 9)

    def test_deadline_only(self):
        rows = data("timed")
        self.assertEqual(len(rows), 148)
        for r in rows:
            if r["case"] == "stuck":
                # Negative control. A mechanical failure is invisible to a time-only driver.
                self.assertEqual(
                    (r["mismatch"], r["rekey"], r["RF1_inhibit"]), ("1", "TX", "0")
                )
                self.assertEqual(float(r["watts"]), 0)
            if r["case"] == "tail":
                self.assertFalse(r["first_pending_ms"])
            if r["case"] == "return":
                self.assertEqual(r["mode"], "FAULT")


class Panel(unittest.TestCase):
    def test_peek_copy_and_cg(self):
        d = SAP1024B()
        d.mode = 0x88
        d.display = 0x9C
        d.ram[3200] = 1
        d.ram[3 * 2048 + 8] = 0x21
        d.ram[0] = 0x04

        def send(x):
            d.now = d.ready
            self.assertTrue(d.write(True, x))

        send(0xE0)
        d.now = d.ready
        self.assertEqual(d.read_data(), 0x25)
        send(0xE8)
        self.assertEqual(d.ram[0], 0x25)
        self.assertEqual(d.stores, 40)
        d.ptr = 2560
        send(0xE0)
        self.assertTrue(d.status() & 64)
        d.ptr = 0
        send(0xE0)
        self.assertFalse(d.status() & 64)
        send(0x8C)
        send(0xE8)
        self.assertTrue(d.status() & 64)
        self.assertEqual(d.stores, 40)
        d.ram[0] = 13
        self.assertEqual(d.raster(bytes(1024))[0], 0x21 ^ 63)
        d.blink_off = True
        self.assertEqual(d.raster(bytes(1024))[0], 0)

    def test_bench(self):
        tiles = data("tiles")
        self.assertEqual(len(tiles), 37)
        for row in tiles:
            self.assertEqual(row["result"], "PASS")
            self.assertEqual(int(row["over_budget"]), 0)
        self.assertEqual(len(data("render-all")), 629)
