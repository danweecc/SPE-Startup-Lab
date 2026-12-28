"""Regenerate the stock per-build table and verify offline traces."""

import csv
import unittest
from collections import Counter, defaultdict
from pathlib import Path

from pa_modules import Modules

ROOT = Path(__file__).parent.parent / "hardware" / "inhibit-study"


def load(name):
    with (ROOT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def groups(name):
    g = defaultdict(list)
    for x in load(name):
        g[x["build"], x["phase"]].append(x)
    return g


def path(t, k="inhibit"):
    return "".join(x[k] for i, x in enumerate(t) if not i or t[i - 1][k] != x[k])


def changed(t):
    return len({(x["x20"], x["x21"], x["x22"]) for x in t}) > 1


def summarize():
    a, b, c = map(groups, ("routes", "checks", "extra"))
    for n in dict.fromkeys(n for n, k in a):
        row = dict(build=n)
        for g, labels in [
            (
                a,
                [
                    "operate",
                    "ant_rx",
                    "ant_tx",
                    "7140",
                    "7160",
                    "tune",
                    "so1",
                    "so3",
                    "so2",
                    "so0",
                    "so_selected2",
                ],
            ),
            (
                b,
                [
                    "both",
                    "second",
                    "Drive trip",
                    "SWR trip",
                    "link",
                    "replay1",
                    "replay2",
                ],
            ),
            (c, ["select", "ptt2", "select_tx", "power_tx", "trip_tx"]),
        ]:
            for k in labels:
                row[k] = path(g[n, k]) or "-"
        for k in ("ant_rx", "ant_tx", "7140", "7160", "tune"):
            row[k + "_changed"] = int(changed(a[n, k]))
        for k in ("Drive trip", "SWR trip", "link"):
            row[k + "_bias"] = path(b[n, k], "RF1")
        yield row


class Traces(unittest.TestCase):
    def test_routes(self):
        a = list(summarize())
        self.assertEqual(len(a), 37)
        for k in ["7140", "7160"]:
            self.assertEqual(Counter(x[k] for x in a), {"1": 33, "3": 4})
        for k, count in [
            ("ant_rx", 35),
            ("ant_tx", 0),
            ("7140", 37),
            ("7160", 36),
            ("tune", 37),
        ]:
            self.assertEqual(sum(x[k + "_changed"] for x in a), count)
        self.assertTrue(
            all(
                x["tune"] == "1"
                and x["Drive trip_bias"] == "01"
                and x["link_bias"] == "0"
                for x in a
            )
        )
        self.assertEqual(sum(x["replay1"] == "1" and x["replay2"] == "2" for x in a), 4)
        self.assertEqual(sum(x["SWR trip_bias"] == "01" for x in a), 35)

    def test_link(self):
        a = load("link")
        self.assertEqual(len({(x["build"], x["side"], x["stage"]) for x in a}), 222)
        for x in a:
            tx = x["stage"] == "tx"
            self.assertEqual(x["mode"], "TX" if tx else "FAULT")
            self.assertEqual(x["ack"], x["mask"])
            self.assertEqual(x["mask"], x["side"] if tx else "3")
            self.assertEqual(float(x["watts"]) > 0, tx)
            self.assertEqual((x["permit1"], x["permit2"]), ("0", "0"))

    def test_thermal(self):
        m = Modules(6, 25)
        self.assertEqual(m.update(0.02, True, 0), 0)
        self.assertAlmostEqual(m.update(0.02, True, 48), 0.5)
        m.temp[0] = 65
        m.trim[1] = 0.8
        m.connected[2] = False
        m.update(0.01, True, 48)
        self.assertGreater(m.currents[0], m.currents[3])
        self.assertLess(m.currents[1], m.currents[3])
        self.assertEqual(m.currents[2], 0)
        m.heat(1, 25, 600)
        self.assertGreater(m.temp[3], m.temp[1])
        self.assertEqual(m.update(0.0005, False, 48), 0)
        self.assertLess(m.gate, 0.1)


if __name__ == "__main__":
    a = list(summarize())
    with (ROOT / "summary.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=a[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(a)
    unittest.main()
