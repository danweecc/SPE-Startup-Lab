import unittest
from collections import Counter
from antenna_detector import family, ratio
from flash import catalog
from wiring import read
from pin_inspector import sites


class Measurements(unittest.TestCase):
    def cases(self, file, key, count):
        data = read(file)
        self.assertEqual(
            Counter(x["build"] for x in data),
            Counter({x["build"]: count for x in read("board-builds")}),
        )
        return {(x["build"], x[key]): x for x in data}

    def test_detectors(self):
        a = self.cases("chain", "case", 8)
        alternate = set()
        for (name, k), row in a.items():
            b = a[name, "base"]
            if k == "no_RF":
                self.assertEqual((row["ANT_SWR"], row["PA_SWR"]), ("0", "0"))
                continue
            self.assertEqual(row["PA_SWR"] != b["PA_SWR"], k in ("PD1", "PR1"))
            self.assertEqual(row["average_dW"] != b["average_dW"], k == "PD1")
            if k == "PD1" and row["ANT_SWR"] != b["ANT_SWR"]:
                alternate.add(name)
        self.assertEqual(alternate, {"29_04_25_A_T.pk4", "08_06_26_A_T.pk4"})
        self.assertEqual(
            Counter(
                (x["period_calls"], x["pairs"], x["minimum_scaled_forward"])
                for x in read("fast-sites")
            ),
            {("47", "32", "26"): 31, ("47", "32", "21"): 5, ("42", "32", "21"): 1},
        )

    def test_peak(self):
        a = self.cases("isolated", "mode", 6)
        hold = self.cases("split", "mode", 6)
        for (n, k), r in a.items():
            if k == "standby":
                continue
            b = a[n, "operate"]
            for key in ["average_dW", "PA_SWR", "ANT_SWR"]:
                self.assertEqual(b[key], r[key], (n, k, key))
            self.assertEqual(r["LCD"] != b["LCD"], k in ("pulse_AN0", "pulse"))
            self.assertNotEqual(hold[n, "pulse_AN4"]["LCD"], hold[n, "operate"]["LCD"])

    def test_identity(self):
        families = {x["name"]: family(x["images"][0]["sha"]) for x in catalog()}
        data = read("rf-ident")
        self.assertEqual(
            Counter(x["mode"] for x in data),
            {"standby": 117, "operate": 117, "pulse": 117, "unconfirmed": 1},
        )
        for x in data:
            if x["mode"] == "unconfirmed":
                self.assertIn("Wrong Firmware", x["LCD"])
                continue
            series = 1 if x["identity"] == "61" else 2
            self.assertEqual(
                int(x["ANT_SWR"]),
                ratio(families[x["build"]], series, int(x["op"]), 240, 48, 180),
            )

    def test_protection(self):
        a = self.cases("pa-full", "case", 14)
        self.assertEqual(
            Counter(k for (_, k), r in a.items() if r["RF1_ms"]),
            {
                "Drive trip": 37,
                "SWR trip": 35,
                "reflected": 10,
                "reverse_only": 10,
                "combined": 37,
                "zero_forward_high_I": 34,
                "zero_lowV": 34,
                "zero_highV": 34,
            },
        )
        for (n, k), r in a.items():
            self.assertEqual(bool(r["warning_ms"]), bool(r["RF1_ms"]))
            if k == "combined":
                self.assertNotEqual(r["RF0"], a[n, "normal"]["RF0"])

    def test_fans(self):
        a = self.cases("fan-matrix", "phase", 17)
        for (n, k), r in a.items():
            if k.startswith("omit"):
                self.assertEqual(
                    r["tag07"][-2:],
                    ["1f", "1e", "1d", "1b", "17", "1f", "1f"][int(k[-1])],
                )
            if k == "start":
                self.assertIn(("CPU1", "RB0"), sites(n))
                self.assertIn(("CPU2", "RB2"), sites(n))
