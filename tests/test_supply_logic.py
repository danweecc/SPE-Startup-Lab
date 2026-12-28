import csv
import unittest
from pathlib import Path

from pa_supply import Settings, configure, profiles
from supply_logic import PeerRequest
from test_pa_supply import fixture


def rows(n):
    with (Path(__file__).parent.parent / "hardware" / ("supply-" + n + ".csv")).open() as f:
        return list(csv.DictReader(f))


class SupplyStudy(unittest.TestCase):
    def test_fields(self):
        peers = {}
        count = 0
        for x in rows("control"):
            if not x["forced_76"]:
                continue
            name = x["build"]
            p = peers.setdefault(name, PeerRequest(name))
            stage = x["stage"]
            actual = p.update(
                int(x["forced_76"]),
                int(x["forced_54"]),
                24,
                stage == "alt_tx",
                700 if stage == "alt_end" else 450,
            )
            self.assertEqual(actual, (int(x["RF0"]), int(x["RG10"])), (name, stage))
            count += 1
        self.assertEqual(count, 37 * 21)

    def test_timer(self):
        for temp, duration in [
            (24, 30000),
            (30, 60000),
            (39, 120000),
            (40, 180000),
            (49, 240000),
            (55, 300000),
            (60, 360000),
        ]:
            p = PeerRequest("08_06_26_A.pk1")
            p.update(3, 1, temp, True)
            p.update(3, 1, temp, False)
            self.assertEqual(p.remaining, duration)
            self.assertEqual(p.update(3, 1, temp, False, duration)[0], int(temp >= 40))
            self.assertEqual(p.update(3, 1, 39, False, 1)[0], 0)

    def test_feedback(self):
        a = [x for x in rows("paths") if x["stage"].startswith("adc")]
        self.assertEqual(len(a), 185)
        for x in a:
            raw = int(x["raw1"])
            self.assertEqual(raw, int(x["stage"][3:]))
            self.assertEqual(
                ((7820 * raw + 5000) // 10000) * int(x["gain"]) // 1000, int(x["V"])
            )

    def test_paired(self):
        a = rows("standby-paired")
        self.assertEqual(len(a), 222)
        for x in a:
            self.assertEqual(x["guest_RF1"], "1")
            self.assertEqual(x["same_payload"], "1")
            if x["stage"] == "feedback":
                self.assertEqual(x["guest_match_ms"], "1.5")
                self.assertIn(x["original_match_ms"], ("180.0", "180.5"))

    def test_remote_sources(self):
        for name, count in [("wake", 23), ("wake-late", 37)]:
            data = rows(name)
            released = [x for x in data if x["stage"] == "last_release"]
            self.assertEqual(len(released), 37)
            self.assertEqual(sum(x["live"] == "0" for x in released), count)
            for x in data:
                if x["stage"] in ("DTR_only", "both"):
                    self.assertEqual(x["live"], "0")
                elif x["stage"] in ("front", "KTerm"):
                    self.assertEqual(
                        (x["live"], x["remote"], x["ON_ALIM"]), ("1", "0", "1")
                    )
                elif x["stage"] == "last_release":
                    self.assertEqual(x["status_bit4"], "0")
                    if x["live"] == "0":
                        self.assertGreater(int(x["changed_bytes"]), 0)
                else:
                    self.assertEqual(
                        (x["live"], x["RG15"], x["status_bit4"]), ("1", "0", "1")
                    )

    def test_power(self):
        self.assertEqual([r["live"] for r in rows("released")], ["0"] * 37)
        self.assertEqual([r["live"] for r in rows("off37")], ["1"] * 37)
        for sha, p in profiles().items():
            r = fixture(p, sha)
            b = r.board
            configure(
                b,
                Settings(
                    p["volts"],
                    p["codes"],
                    rise=0,
                    fall=50,
                    require_rf_sample=True,
                    voltage_sensor=0.5,
                ),
            )
            q = b.pa_model
            r.m.lines[5] = 0
            q.step(b)
            self.assertIsNone(q.inputs.rf_quiet)
            self.assertEqual(q.draw(b, 100), 0)
            q.observe_rf(1, 0)
            q.step(b)
            self.assertFalse(q.inputs.rf_quiet)
            self.assertGreater(q.draw(b, 100), 0)
            q.inject(b)
            self.assertEqual(r.p.adc[1], round(b.vout * 5 / 0.782))
            b.live = False
            q.step(b)
            self.assertFalse(q.enabled)
            self.assertGreater(q.rail, 0)
            self.assertEqual(q.draw(b, 100), 0)


if __name__ == "__main__":
    unittest.main()
