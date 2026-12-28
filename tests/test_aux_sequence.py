"""Regression checks for the 2K rail dependencies and stock frame replay."""
import csv
from pathlib import Path
import unittest
from types import SimpleNamespace
from aux_sequence import cold_orders, reference_cases
from framed_link import FramedLink


def data(name):
    path = Path(__file__).resolve().parents[1] / "hardware/p0-study" / (name+".csv")
    with path.open() as f:
        return list(csv.DictReader(f))


class Sequencing(unittest.TestCase):
    def test_orders(self):
        orders = list(cold_orders())
        self.assertEqual(len(set(x[0] for x in orders)), 40)
        for _, _, r in orders:
            self.assertTrue(r.k4_request)
            self.assertFalse((r.logic1 or r.logic2) and not r.five)
            self.assertEqual(r.exposure, "no_drain")

    def test_charged(self):
        r = reference_cases()
        self.assertEqual(r["cpu1_reset"].exposure, "unknown")
        self.assertEqual(r["cpu2_reset"].exposure, "possible")
        self.assertEqual(r["cpu1_reset_trip"].bias, "inhibit")
        self.assertEqual(r["minus_missing_inhibit"].record(), ("inhibit", "unknown", "unknown"))

    def test_adc(self):
        rows = data("partial-supply")
        self.assertEqual(len({(r["build"],r["channel"]) for r in rows}), 18)
        for r in rows:
            self.assertEqual((r["samples"], r["inhibited"]), ("2400", "0"))
            value = {"3":"+12.0", "4":"-12.0", "5":"+ 5.0"}[r["channel"]]
            self.assertIn(value, r["before"])
            self.assertNotIn(value, r["dropped"])
            self.assertIn(value, r["restored"])

    def test_registers(self):
        rows = data("boot-controls")
        self.assertEqual(len({(r["build"],r["RCON"],r["cpu"]) for r in rows}), 148)
        for r in rows:
            self.assertEqual(r["accesses"], "0")
            self.assertEqual(r["SPI2CON"], "0xc0008a00" if r["cpu"] == "1" else "0x80008a20")
            self.assertEqual(r["BRG"], "0x7c" if r["build"] == "17_05_11_A.pk1" else "0x0")
            if r["RCON"] == "0x1":
                self.assertIn("/f618/2b ", r["direct"])
                self.assertTrue(r["direct"].endswith("/f610/23"))

    def test_sync(self):
        def chip(value):
            return SimpleNamespace(c=SimpleNamespace(get=lambda addr: value))
        m, p = chip(0xc0008a00), chip(0x80008a20)
        link = FramedLink()
        for fault, prefix in (("early",(2,4)), ("truncated",(1,3)), ("missing",None)):
            link.inject(fault)
            self.assertFalse(link.accept(m,p,65538,196612,True))
            self.assertEqual(link.prefix, prefix)
            self.assertTrue(link.accept(m,p,1,2,True))
            self.assertEqual(link.last,(1,2))
        self.assertEqual(link.relocks,3)
        self.assertFalse(link.accept(m,p,1,2,False))
        with self.assertRaises(ValueError):
            link.accept(p,m,1,2,True)

    def test_replays(self):
        self.assertEqual(len(data("frame-replay")), 111)
        for r in data("frame-replay"):
            self.assertEqual(float(r["next_frame_ms"]), 0.5)
            self.assertGreater(int(r["tag7"]),0)
        rows = data("sync37")
        self.assertEqual(len({(r["build"],r["cpu"]) for r in rows}),74)
        for r in rows:
            self.assertEqual((r["live"],r["remote"]),("1","1"))
            self.assertLessEqual(float(r["frame_ms"]),float(r["tag7_ms"]))
            self.assertLessEqual(float(r["tag7_ms"]),float(r["read_ms"]))

    def test_meters(self):
        rows = data("meters")
        self.assertEqual(len({(r["build"],r["change"]) for r in rows}),111)
        for r in rows:
            self.assertLess(float(r["latency_ms"]), 150)
