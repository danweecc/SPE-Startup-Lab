"""Check and summarize stock PA command traces without loading firmware."""

import csv
import unittest
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent / "hardware" / "rail-study"
PHASES = ("alc", "alc31", "alc67", "alc103")


def load():
    g = defaultdict(list)
    for path in ["ptt-rails.csv", "ptt-extra.csv"]:
        with (ROOT / path).open() as f:
            for x in csv.DictReader(f):
                g[x["build"], x["case"]].append(x)
    return g


def first(t, k, v):
    return next((float(x["ms"]) for x in t if x[k] == v), None)


def summary(g):
    for name, c in g:
        if c != "alc":
            continue

        def lead(k):
            t = g[name, k]
            return first(t, "RF0", str(int(name.endswith("pk1")))) - first(
                t, "RF1", "0"
            )

        t = g[name, c]
        z = g[name, "longzero"]
        p = g[name, "powerPot"]
        yield dict(
            build=name,
            early20=int(first(g[name, "early"], "RF1", "0") is not None),
            **{k + "_lead": lead(k) for k in PHASES},
            alc_ms=first(t, "ALC", "2"),
            p0_ms=next(float(x["ms"]) for x in t if x["P0"]),
            p1_ms=next((float(x["ms"]) for x in t if x["P1"]), None),
            kout_ms=first(t, "KOUT", "1"),
            kin_ms=first(t, "RD6", "1"),
            bias_ms=first(t, "RF1", "0"),
            spi_ms=first(t, "ctl", "1"),
            supply_ms=first(t, "RF0", str(int(name.endswith("pk1")))),
            zero_bias_delay=first(z, "RF1", "0") - first(z, "event", "assert"),
            zero_hold=first(z, "event", "release") - first(z, "event", "assert"),
            power_lead=first(p, "level", p[-1]["level"]) - first(p, "RF1", "0"),
        )


class Timing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = load()
        cls.rows = list(summary(cls.g))

    def test_phase(self):
        self.assertEqual((len(self.g), len(self.rows)), (555, 37))
        self.assertEqual(
            [sum(x[k + "_lead"] > 0 for x in self.rows) for k in PHASES],
            [32, 37, 25, 11],
        )
        for x in self.rows:
            self.assertEqual(x["supply_ms"] - x["spi_ms"], 0.5)
            self.assertTrue(x["kout_ms"] <= x["kin_ms"] <= x["bias_ms"])
            self.assertGreater(x["power_lead"], 0)
            self.assertGreater(x["zero_hold"], 5200)
            self.assertIsNone(first(self.g[x["build"], "held"], "RF1", "0"))

    def test_feedback(self):
        for row in self.rows:
            for c in ("slow", "fast", "rf", "zero", "longzero"):
                t = self.g[row["build"], c]
                b = first(t, "RF1", "0")
                self.assertEqual(
                    b - first(t, "event", "assert"), row["zero_bias_delay"]
                )
                if c in ("zero", "longzero"):
                    for x in t:
                        if (
                            b <= float(x["ms"]) < first(t, "event", "release")
                            or x["event"] == "held"
                        ):
                            self.assertEqual(
                                tuple(
                                    x[k] for k in ("V10", "adc", "RF1", "RD6", "KOUT")
                                ),
                                ("0", "0", "0", "1", "1"),
                            )


if __name__ == "__main__":
    rows = list(summary(load()))
    with (ROOT / "ptt-summary.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    unittest.main()
