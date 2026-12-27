from test_exciter import Exciter as Base
import unittest
from virtual_pa import VirtualPA


class Link(unittest.TestCase):
    rig = Base.rig

    def run_case(self, fault):
        r = self.rig()
        r.save_preferences(
            dict(
                r.prefs,
                pc=True,
                couple=True,
                alc=True,
                levels={"12": 20, "13": 20, "14": 20},
            )
        )
        r.loop_radio = True
        r.radio_fault = fault
        r.advance(370)
        r.put(111, 13)
        r.advance(95)
        r.pa = VirtualPA("sample.pk2", 60, 0.5, 25)
        r.pa.bridge = True
        r.load = 50 + 0j
        r.p.port[5] = 0
        r.advance(1110)
        v = r.pa.output
        self.assertTrue(v["bias"])
        self.assertFalse(r.info()["PA"])
        self.assertEqual(v["source_drive"], 12 if fault == "normal" else 45)
        self.assertGreater(v["reduction"], 0)
        if fault == "lost":
            self.assertFalse(r.info()["pc_status"][0] & 65536)
        if fault == "normal":
            r.radio_fault = "lost"
            r.advance(100)
            self.assertEqual(r.radio_power[0], 20)
            r.p.port[5] = 4096
            r.advance(120)
            r.put(111, 13)
            r.advance(150)
            self.assertEqual(r.mode, "STANDBY")
            self.assertEqual(r.radio_power[0], 20)

    def test_drop_restore(self):
        self.run_case("normal")

    def test_ignored(self):
        self.run_case("ignore")

    def test_no_link(self):
        self.run_case("lost")


del Base
