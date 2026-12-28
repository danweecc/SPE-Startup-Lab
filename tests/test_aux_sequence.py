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

    def test_bias_balance(self):
        from aux_sequence import bias_balance
        cases = reference_cases()
        for key in ("plus_missing", "minus_missing", "u13_unpowered"):
            self.assertIsNone(bias_balance(cases[key], buffer_v=5, trip_v=0))
        tx = cases["tx"]
        self.assertIsNone(bias_balance(tx, buffer_v=None, trip_v=0))
        self.assertLess(bias_balance(tx, buffer_v=0, trip_v=0), 0)
        self.assertLess(bias_balance(tx, buffer_v=3.3, trip_v=0), 0)
        self.assertGreater(bias_balance(tx, buffer_v=5, trip_v=0), 0)
        self.assertGreater(bias_balance(tx, buffer_v=0, trip_v=4), 0)

    def test_reset_handoff(self):
        rows = data("reset-callers")
        self.assertEqual(len({r["build"] for r in rows}), 37)
        self.assertEqual(sum(r["wait2"] == "1000" for r in rows), 5)
        for r in rows:
            self.assertIn(r["screen"], ("24", "26", "27"))
            self.assertEqual((r["wait1"], r["reset_after_error"], r["corrupt_rejected"]),
                             ("500", "pass", "pass"))

    def test_missing_release(self):
        rows = data("outage37")
        self.assertEqual(len({(r["build"], r["event"]) for r in rows}), 37*15)
        for r in rows:
            if r["event"] == "release":
                self.assertEqual((r["ptt"], r["remote_low"], r["inhibit"]), ("", "1003.5", ""))
            if r["event"] == "control":
                self.assertEqual(r["ptt"], "10.5")
                self.assertTrue(r["inhibit"])
            if r["event"].startswith("CAT-RX"):
                self.assertTrue(r["cat14250"])
        rows = data("rekey37")
        self.assertEqual(len(rows), 37)
        for r in rows:
            self.assertFalse(r["first_ptt_before_5s"])
            self.assertGreater(float(r["first_inhibit"]), 5300)

    def test_independent_timeouts(self):
        rows = data("freshness")
        self.assertEqual(len({(r["build"],r["tag"]) for r in rows}), 185)
        for r in rows:
            self.assertLessEqual(float(r["fault_ms"]), 12)
            self.assertEqual(r["after_resume"], "FAULT")

    def test_bitmap_updates(self):
        rows = data("refresh-delta")
        self.assertEqual(len({(r["build"],r["change"]) for r in rows}), 111)
        for r in rows:
            self.assertLess(float(r["latency_ms"]), 80)
        rows = data("lcd-delta")
        self.assertEqual(sum(int(r["screens"]) for r in rows), 518)
        for r in rows:
            self.assertEqual((r["result"],r["over_budget"]), ("PASS","0"))

    def test_charged_restart(self):
        for table, scenarios in (("charged", 5), ("dips", 5)):
            rows = data(table)
            end = {(r["build"],r["event"]):r for r in rows if float(r["ms"]) == 2500}
            self.assertEqual(len(end), 37*scenarios)
            for (_,event),r in end.items():
                if event in ("release","dip2"):
                    self.assertEqual((r["RF1"],r["mask"],r["enabled"],r["KOUT"]), ("0","3","1","1"))
                if event == "isolated":
                    self.assertEqual((r["RF1"],r["mask"],r["enabled"]), ("0","1","0"))
                if event in ("main","both","dip1","dip12","dip21"):
                    self.assertEqual((r["RF1"],r["enabled"]), ("1","0"))
        pulses = [r for r in data("charged") if r["event"]=="release" and r["ms"]=="752.0"]
        self.assertEqual(len(pulses),37)
        self.assertTrue(all(r["mask"]=="1" for r in pulses))

    def test_analog_interruptions(self):
        rows = data("analog-dips")
        self.assertEqual(len(rows),180)
        for r in rows:
            if "0" in (r["plus"], r["minus"], r["five"]):
                self.assertEqual(r["bias"],"unknown")
            if r["five"]=="0":
                self.assertEqual((r["reset1"],r["reset2"],r["RF1"]),("1","1","Z"))

    def test_trip_timing(self):
        from collections import Counter
        timers = data("trip-timers")
        self.assertEqual(len({(r["build"],r["event"]) for r in timers}),74)
        self.assertTrue(all(r["store"]==r["write_pc"] for r in timers))
        self.assertEqual(Counter(int(r["ticks"]) for r in timers if r["event"]=="21"),
                         {20:1,50:7,100:21,1000:8})
        self.assertEqual(len(data("trip-delay")),148)

    def test_repeated_reports(self):
        for name,limit in (("repeated",15),("drop-sequence",12)):
            rows = data(name)
            self.assertEqual(len({(r["build"],r["tag"]) for r in rows}),185)
            for r in rows:
                self.assertLessEqual(float(r["fault_ms"]),limit)
                self.assertEqual(r["after_resume"],"FAULT")

    def test_columns(self):
        rows = data("columns")
        self.assertEqual(len(rows),111)
        self.assertTrue(all(float(r["latency_ms"])<=56 for r in rows))
        screens = data("lcd-columns")
        self.assertEqual(sum(int(r["screens"]) for r in screens),518)
        self.assertTrue(all((r["over_budget"],r["result"])==("0","PASS") for r in screens))
