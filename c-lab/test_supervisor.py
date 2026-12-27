"""Tests for the replacement pair. Compile WATCH first."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from settings import catalog, SIM, create, defaults, edit_image
from settings_lab import Pair


class Supervisor(unittest.TestCase):
    def new(self, i=7, patch=None):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        file = Path(d.name) / "trial"
        image = defaults(i)
        create(file, i, edit_image(i, image, patch)[0] if patch else image)
        return Pair(None, file)

    def test_supply_watch(self):
        for i, build in enumerate(catalog()):
            with self.subTest(build=build["name"]):
                r = self.new(i)
                r.p.port[0] &= ~0xC000
                if build["name"].endswith("pk1"):
                    r.supply_watch(expect_2k=True)
                else:
                    with self.assertRaises(ValueError):
                        r.supply_watch(expect_2k=True)
                for _ in range(12):
                    r.step()
                self.assertEqual(r.p.report()["fault"], 0)
                r.p.port[0] |= 0x8000
                for _ in range(12):
                    r.step()
                self.assertEqual(r.p.report()["fault"], 0)
                if build["name"].endswith("pk1"):
                    r.p.port[0] |= 0x4000
                else:
                    r.supply_watch(failed=True)
                for _ in range(12):
                    r.step()
                self.assertTrue(r.p.report()["fault"] & 2)
                r.supply_watch()
                for _ in range(12):
                    r.step()
                self.assertEqual(r.m.state, "FAULT")
                self.assertEqual(r.p.state, "FAULT")

    def test_protection(self):
        for i in range(len(catalog())):
            with self.subTest(i=i):
                r = self.new(i)
                self.assertEqual(r.m.state, "READY")
                r.m.adc[5] = 330
                for _ in range(12):
                    r.step()
                for c in (r.m, r.p):
                    self.assertEqual(c.state, "FAULT")
                    self.assertTrue(c.report()["fault"] & 4)

    def test_dashboard_radios(self):
        from types import SimpleNamespace

        from dashboard import request
        from settings import choices, summary

        for i in (7, 24):
            for row in choices(i):
                if row["radio"] in ("NONE", "SPE"):
                    continue
                with self.subTest(
                    i=i, radio=row["radio"], model=row["model"], option=row["option"]
                ):
                    spec = {k: row[k] for k in ("radio", "model", "option") if row[k]}
                    band = row["model_code"] == "14"
                    if not band:
                        spec["baud"] = 9600
                    r = self.new(i, {"cat2": spec})
                    state = summary(*r.snapshot)
                    server = SimpleNamespace(request=lambda *args, state=state: state)
                    request(
                        r,
                        server,
                        {
                            "generation": state["generation"],
                            "action": "stimulus",
                            "source": "cat2",
                            "khz": 5 if band else 14050,
                            "watts": 0,
                            "swr": 1,
                            "temp": 30,
                            "ptt": False,
                        },
                    )
                    for _ in range(25):
                        r.step()
                    self.assertEqual(r.m.c.get(SIM + 144), 14175 if band else 14050)
                    self.assertFalse(r.m.changes)

    def test_one_active(self):
        for i in (7, 11, 24):
            r = self.new(i, {"cat2": {"radio": "NONE"}})
            self.assertTrue(r.serial)
            r.p.rx[1].extend(bytes.fromhex("fefe00a4000000051400fd"))
            for _ in range(40):
                r.step()
            self.assertEqual(r.m.c.get(SIM + 140), 14050)
            self.assertEqual(r.m.c.get(SIM + 144), 0)

    def test_shared_endpoint(self):
        r = self.new(24)
        for freq, slot in [
            (14200, 77),
            (14195, 77),
            (14160, 76),
            (14200, 76),
            (14211, 77),
        ]:
            r.m.c.put(SIM + 4, freq)
            for _ in range(150):
                r.step()
            self.assertEqual((r.m.c.get(SIM + 240) & 65535) - 1, slot)

    def test_causes(self):
        for kind in ("high", "low", "current", "swr", "input", "peer", "link"):
            with self.subTest(kind=kind):
                r = self.new()
                if kind == "peer":
                    r.p.port[0] = 0
                if kind == "high":
                    r.m.adc[6] = 560
                if kind == "low":
                    r.m.adc[6] = 270
                if kind == "current":
                    r.m.adc[7] = 600
                if kind == "input":
                    r.m.c.put(SIM + 248, 101)
                if kind == "swr":
                    r.m.adc[2:4] = [150, 51]
                if kind == "link":
                    r.m.c.put(SIM + 152, 0)
                for _ in range(840 if kind == "link" else 12):
                    r.step()
                self.assertEqual(r.m.state, "FAULT")
                self.assertEqual(r.p.state, "FAULT")
                if kind in ("peer", "link"):
                    self.assertTrue(r.m.report()["fault"] & 64)
                r.m.adc[2:8] = [0, 0, 0, 75, 480, 0]
                r.p.port[0] = 0xC001
                for _ in range(12):
                    r.step()
                self.assertEqual(r.m.state, "FAULT")

    def test_tune_interruption(self):
        for kind in ("ptt", "counter", "rf"):
            r = self.new()
            r.m.c.put(SIM + 4, 14050)
            for _ in range(180):
                r.step()
            r.m.c.put(SIM + 28, 2)
            for _ in range(10):
                r.step()
            self.assertEqual(r.m.c.get(SIM + 32), 1)
            if kind == "ptt":
                r.p.port[5] = 0
            if kind == "counter":
                r.m.c.put(SIM + 4, 14051)
            if kind == "rf":
                r.m.adc[2] = 20
            for _ in range(10):
                r.step()
            self.assertEqual(r.m.state, "FAULT")
            self.assertFalse(r.m.changes)
