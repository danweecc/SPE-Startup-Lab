"""Firmware-free cross-checks of independent paired application captures."""

import csv
import unittest
from collections import defaultdict
from pathlib import Path


def data(name):
    with (
        Path(__file__).parent.parent / "hardware" / "rf-study" / (name + ".csv")
    ).open() as f:
        yield from csv.DictReader(f)


def edge(rows, key):
    return next((r for r in rows if key in r["event"].split("+")), None)


class Gate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trials = defaultdict(list)
        for r in data("gate"):
            cls.trials[r["build"], r["target"], r["case"]].append(r)
        cls.names = {k[0] for k in cls.trials}

    def test_matrix(self):
        self.assertEqual(len(self.names), 37)
        self.assertEqual(len(self.trials), 37 * 38)
        for v in self.trials.values():
            self.assertEqual(v[0]["us"], "0")
            self.assertEqual(v[-1]["us"], "700000")

    def test_counter(self):
        for n in self.names:
            for t, key in (("7160", "L"), ("14060", "filter")):
                trials = {
                    c: v
                    for (name, target, c), v in self.trials.items()
                    if (name, target) == (n, t)
                }
                self.assertEqual(len(trials), 17)
                self.assertIsNone(edge(trials["no_count"], key))
                for c, v in trials.items():
                    if c == "no_count":
                        continue
                    if t == "7160" and n.endswith(".pk5"):
                        self.assertIsNone(edge(v, key))
                        self.assertIsNone(edge(v, "C"))
                        continue
                    r = edge(v, key)
                    self.assertIsNotNone(r, (n, t, c))
                    if t == "14060":
                        self.assertEqual(
                            v[-1]["filter"], "2" if n.endswith(".pk1") else "32"
                        )
                    else:
                        self.assertEqual((v[-1]["L"], v[-1]["C"]), ("12", "90"))
                    if c in ("held", "higher", "rail_low", "idle", "steady", "dark"):
                        self.assertEqual((r["Vraw"], r["Iraw"]), (r["Vset"], r["Iset"]))
                        self.assertEqual(int(r["PA_dW"]) > 0, c != "dark")
                    if c in ("step_RF", "input_off", "no_peak", "ant_off"):
                        self.assertEqual(r["us"], edge(trials["held"], key)["us"])
                    if c in ("higher", "rail_low", "idle", "dark", "drop30"):
                        self.assertLessEqual(
                            abs(int(r["us"]) - int(edge(trials["steady"], key)["us"])),
                            100,
                        )

    def test_loads(self):
        loads = defaultdict(dict)
        for r in data("gate-loads"):
            k = r["build"], r["target"]
            self.assertNotIn(r["field"], loads[k])
            loads[k][r["field"]] = r
        self.assertEqual(len(loads), 73)
        for (n, t), v in loads.items():
            s = edge(self.trials[n, t, "held"], "L" if t == "7160" else "filter")
            self.assertEqual(len(v), 17)
            for k, r in v.items():
                self.assertEqual(s["us"], r["command_us"])
                if k in s:
                    self.assertEqual(s[k], r["value"])
            for k, x in zip(
                "avg0 avg1 avg2 avg3 avg4 pep8".split(), [180, 8, 180, 8, 100, 180]
            ):
                self.assertEqual(int(v[k]["value"]), x)
                self.assertGreater(int(v[k]["reads"]), 0)
            self.assertGreater(int(v["peak_dW"]["value"]), 0)

    def test_ptt(self):
        for n in self.names:
            for key in ("RF1", "KIN", "KOUT"):
                times = set()
                for c in ("PTT_live", "PTT_no_count", "PTT_tail", "PTT_quiet"):
                    r = edge(self.trials[n, "7140", c], key)
                    times.add(int(r["us"]))
                    self.assertEqual(r[key], "1" if key == "RF1" else "0")
                self.assertEqual(len(times), 1)
                self.assertLess(max(times), 30000)
