"""Run against firmware-free measurements and the virtual wiring catalog."""

import unittest
from collections import Counter

from pa_supply import Settings, configure, profiles
from test_pa_supply import fixture
from wiring import inventory, read, selector_2011


class Evidence(unittest.TestCase):
    def test_start(self):
        runs = read("remote-arm")
        self.assertEqual(len(runs), 111)
        blocked = set()
        for x in runs:
            early = x["CAT_fixture"] == "0" and x["release_ms"] == "6525"
            self.assertEqual(x["live"], str(int(x["at_release"] == "0")))
            if x["live"] == "1":
                self.assertTrue(early)
                self.assertIn("CAT NONE", x["screen"])
                blocked.add(x["build"])
            else:
                self.assertEqual(x["at_release"], "2")
        self.assertEqual(len(blocked), 14)
        self.assertEqual(
            blocked, {x["build"] for x in read("acquisition-sites") if x["M_6000"]}
        )

    def test_glitches(self):
        runs = read("remote-reassert")
        self.assertEqual(Counter(x["ticks"] for x in runs), {"1000": 24, "1600": 13})
        for x in runs:
            seq = []
            for s in x["time_flag_state"].split():
                t, state = s.split(":")
                val = int(state[-1])
                if not seq or seq[-1][1] != val:
                    seq.append((float(t), val))
            self.assertEqual([v for _, v in seq], [0, 1, 0, 1, 2, 3, 1, 2, 3, 0])
            self.assertLess(seq[7][0] - seq[6][0], int(x["ticks"]))
            self.assertGreater(seq[7][0] - seq[5][0], int(x["ticks"]))
            self.assertEqual(x["live"], "0")

    def test_adc(self):
        a = read("adc-survey")
        self.assertEqual(len(a), 1700)
        for x in a:
            if x["side"] == "P" or x["AN"] not in ("0", "1"):
                self.assertEqual(x["count"], "1024")
            self.assertEqual(x["packets"], "8")
            self.assertFalse(int(x["word22"]) & 0x7C00)
        for x in read("acquisition-sites"):
            self.assertEqual(
                int(x["P_shift7"]), 7 if x["build"].endswith(".pk1") else 4
            )
            self.assertTrue(x["M_96"] or x["M_shift7"] == "7")

    def test_routing(self):
        self.assertEqual([selector_2011(i)[0] for i in range(4)], [2, 1, 2, 0])
        self.assertEqual(selector_2011(2), selector_2011(0))
        for sha, p in profiles().items():
            if p["two"]:
                r = fixture(p, sha)
                configure(r.board, Settings(p["volts"], (), reference_2011=True))
                r.p.lines[6] = 2
                self.assertEqual(r.board.pa_model.select(r), p["volts"][2])
        self.assertEqual(len(inventory()), 37)
        for n, v in inventory().items():
            self.assertEqual(len(v), 264)
            self.assertEqual(v["CPU2", "RF0"][2], "ON_3KW")
            self.assertEqual(v["CPU2", "RF0"][3] == "2K reference", n.endswith("pk1"))


if __name__ == "__main__":
    unittest.main()
