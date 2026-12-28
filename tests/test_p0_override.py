"""Cross-check stock traces, coupled simulations and virtual-only negative controls."""

import csv
import unittest
from pathlib import Path

from t6963 import SAP1024B


def data(name):
    with (
        Path(__file__).resolve().parents[1] / "hardware/p0-study" / (name + ".csv")
    ).open() as f:
        return list(csv.DictReader(f))


class Overrides(unittest.TestCase):
    def test_service(self):
        table = {(r["file"], r["level"]): r for r in data("stock")}
        entries = [r for r in data("overrides") if r["case"] == "service"]
        self.assertEqual(sum(r["step"] == "save" for r in entries), 33)
        self.assertEqual(
            sum(r["step"] == "enter" and r["changed"] == "0xad=1" for r in entries), 1
        )
        self.assertEqual(
            sum(r["step"] == "reenter" and r["bypass"] == "1" for r in entries), 29
        )
        for r in entries:
            stock = table[r["build"], r["level"]]
            if r["step"] == "reenter":
                self.assertNotIn(":P", r["events"])
                self.assertEqual(r["P0"], stock["command"])
            if r["step"] in ("power", "reselect", "save"):
                self.assertEqual(
                    r["P0"], stock["base" if r["bypass"] == "1" else "command"]
                )
            if r["step"] == "standby":
                self.assertNotEqual(r["bypass"], "1")

    def test_tune(self):
        rows = data("seed")
        self.assertEqual(len(rows), 37)
        self.assertEqual(sum(x["standby_tune"] == "140" for x in rows), 30)
        self.assertEqual(
            sum(x["standby_tune"] == "177" and x["manual_ptt"] == "166" for x in rows),
            6,
        )
        cycles = data("cycles")
        self.assertEqual(len(cycles), 74)
        for r in cycles:
            self.assertEqual(r["flag_after_release"], "0")
            self.assertGreater(float(r["cleared_ms"]), float(r["enable_ms"]))

    def test_switch(self):
        rows = data("interruptions")
        self.assertEqual(len(rows), 259)
        for r in rows:
            self.assertEqual(r["RF1_mask"], "2")
            self.assertEqual(r["mode"], "HOLD" if r["case"] == "normal" else "FAULT")
            if r["case"] == "return":
                self.assertEqual(r["overlap_ms"], r["fault_ms"])
                self.assertEqual(float(r["peak_W"]), 8)
            if r["case"] == "tail":
                self.assertFalse(r["first_pending_ms"])
        panel = data("panel")
        self.assertEqual(len(panel), 110)
        self.assertTrue(all(r["P0_command"] == r["P0_stock"] for r in panel))


class Leader(unittest.TestCase):
    def test_controller(self):
        d = SAP1024B()
        self.assertEqual(d.nominal_frame_hz, 60)
        self.assertEqual(d.mask, 32767)

        def send(command, v):
            d.now = d.ready
            self.assertTrue(d.write(command, v))

        def seek(a):
            send(False, a & 255)
            send(False, a >> 8)
            send(True, 0x24)

        seek(32767)
        send(True, 0xB0)
        send(False, 82)
        send(False, 49)
        send(True, 0xB2)
        seek(32767)
        send(True, 0xB1)
        self.assertEqual(d.status(), 0)
        for v in (82, 49):
            d.now = d.ready
            self.assertEqual(d.status(), 4)
            self.assertEqual(d.read_data(), v)
        send(True, 0xB2)
        seek(0)
        send(True, 0xF9)
        send(True, 0xC5)
        d.now = d.ready
        self.assertEqual(d.status(), 3)
        self.assertEqual(d.read_data(), 51)
        self.assertEqual(d.ptr, 0)
        self.assertEqual(len(data("leader")), 37)
        self.assertTrue(all(r["early"] == "0" for r in data("leader")))
