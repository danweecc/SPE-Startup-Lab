import csv
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

from settings import SIM
from virtual_pa import VirtualPA


def data(name):
    with (Path(__file__).resolve().parents[1] / "hardware" / name).open(
        encoding="utf-8-sig"
    ) as f:
        return list(csv.DictReader(f))


class RailStudy(unittest.TestCase):
    def test_guest(self):
        g = data("rail-study/guest-rails.csv")
        for x in g:
            self.assertEqual((x["permit1"], x["permit2"]), ("0", "0"))
        for stage, state, cause, count in [
            ("ready", "stable", "none", 94),
            ("tx", "stable", "none", 37),
            ("changing", "settling", "none", 37),
            ("brownout", "fault", "low", 37),
            ("latched", "fault", "low", 37),
            ("early_retry", "draining", "none", 37),
            ("residual", "draining", "none", 37),
            ("below_3", "off", "none", 37),
            ("off", "off", "none", 37),
            ("restart", "stable", "none", 37),
            ("freeze", "fault", "stale", 5),
            ("overvoltage", "fault", "high", 5),
            ("stuck_on", "fault", "stuck", 5),
            ("no_start", "fault", "timeout", 5),
            ("no_change", "fault", "timeout", 5),
        ]:
            samples = [x for x in g if x["stage"] == stage]
            self.assertEqual(len(samples), count)
            if count == 37:
                self.assertEqual(len({x["build"] for x in samples}), 37)
            for x in samples:
                self.assertEqual((x["state"], x["cause"]), (state, cause))
                if stage == "early_retry":
                    self.assertEqual(x["mode"], "STANDBY")
                if stage == "below_3":
                    self.assertTrue(0 < float(x["rail"]) < 3)
                if stage == "off":
                    self.assertLess(float(x["rail"]), 0.05)
                if cause != "none":
                    self.assertEqual(float(x["watts"]), 0)

    def test_original(self):
        a = data("rail-study/rail-transitions.csv")
        s = [x for x in a if x["status"]]
        self.assertEqual(len(s), 288)
        self.assertTrue(all(float(x["status"]) == int(x["V10"]) / 10 for x in s))
        self.assertEqual(sum(float(x["lcd"]) != float(x["status"]) for x in s), 74)
        b = data("rail-study/off-final.csv")
        self.assertEqual(len(b), 148)
        self.assertTrue(all(not (int(x["PM8s"]) & 4) for x in b))
        self.assertEqual(
            {x["build"] for x in b if x["adc"] == "500" and int(x["PM5s"]) & 4},
            {
                x["build"]
                for x in data("power-study/voltage-uses.csv")
                if x["below_30"] == "1"
            },
        )

    def test_same_rf(self):
        values = []
        for level in range(3):
            pa = VirtualPA("test.pk2", 8, 0.5, 25, supervised=True)
            pa.rail = pa.rails[level]
            noop = lambda *args: None
            cpu = NS(
                get=lambda addr: (
                    3
                    if addr == SIM + 972 * 4
                    else (
                        level + 1
                        if addr in (SIM + 984 * 4, SIM + 960 * 4)
                        else int(addr == SIM + 988 * 4)
                    )
                ),
                put=noop,
            )
            r = NS(
                m=NS(port={0: 49152}, adc=[0] * 16),
                p=NS(c=cpu, port={5: 0}, adc=[0] * 16),
                mode="TX",
                load=50,
                contacts=NS(network=(0, 0, None)),
                put=noop,
                get=lambda i: {118: level, 960: level + 1}.get(i, 0),
            )
            for _ in range(2000):
                pa.tick(r)
            self.assertEqual(pa.output["watts"], 400)
            values.append(pa.output)
        for key in ["heat", "temp"]:
            self.assertLess(values[0][key], values[1][key])
            self.assertLess(values[1][key], values[2][key])
        self.assertGreater(values[0]["efficiency_pct"], values[2]["efficiency_pct"])
        cpu.get = lambda addr: 0
        r.mode = "STANDBY"
        r.get = lambda i: 0
        for _ in range(2000):
            pa.tick(r)
        self.assertAlmostEqual(pa.rail, 6.81, places=2)
        for _ in range(5400):
            pa.tick(r)
        self.assertLess(pa.rail, 0.05)
