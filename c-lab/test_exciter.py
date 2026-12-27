"""Focused negative controls for replacement CAT and virtual PA."""

from unified import Unified, new_workspace, transaction, Path
from tempfile import TemporaryDirectory
from virtual_pa import VirtualPA
import re, unittest, preferences


class Exciter(unittest.TestCase):
    def rig(self, radio="FLEX-RADIO"):
        td = TemporaryDirectory()
        self.addCleanup(td.cleanup)
        path = Path(td.name) / "station"
        new_workspace(path, 7)
        from settings import choices

        option = next(
            x["option"] for x in choices(7) if x["radio"] == radio and x["bit7"] != "1"
        )
        transaction(path, dict(cat1=dict(radio=radio, baud=9600, option=option)))
        r = Unified(path, True)
        r.frequency(14050)
        r.put(153, 1)
        r.p.dispatch.baud = [9600, 9600]
        r.advance(190)
        return r

    def writes(self, r):
        return re.findall(rb"PC\d{3};", bytes(r.p.tx[1]))

    def test_bad(self):
        r = self.rig()
        self.assertIn(b"PC;", bytes(r.p.tx[1]))
        r.p.dispatch.incoming[1].extend(b"PC10;PC-01;PC101;PC999;PC1a0;")
        r.put(111, 13)
        r.advance(240)
        self.assertEqual(r.mode, "OPERATE")
        self.assertFalse(self.writes(r))

    def test_late(self):
        r = self.rig()
        r.advance(475)
        r.p.dispatch.incoming[1].extend(b"PC082;")
        r.put(111, 13)
        r.advance(50)
        self.assertFalse(self.writes(r))

    def test_other(self):
        r = self.rig("KENWOOD")
        r.p.dispatch.incoming[1].extend(b"PC078;")
        r.put(111, 13)
        r.advance(180)
        self.assertIn(b"IF;", bytes(r.p.tx[1]))
        self.assertNotIn(b"PC", bytes(r.p.tx[1]))

    def test_ptt(self):
        r = self.rig()
        r.p.dispatch.incoming[1].extend(b"PC097;")
        r.advance(25)
        r.put(111, 13)
        r.advance(85)
        self.assertEqual(len(self.writes(r)), 1)
        r.p.port[5] = 0
        r.advance(45)
        r.put(153, 0)
        r.advance(150)
        self.assertEqual(len(self.writes(r)), 1)
        r.p.port[5] = 4096
        r.advance(350)
        self.assertEqual(self.writes(r)[1:], [b"PC097;"])

    def test_limits(self):
        for i, k, v in [
            (9, "0", 51),
            (7, "4", 101),
            (25, "2", 10),
            (7, "72", 25),
            (7, "0", True),
        ]:
            with self.assertRaises(ValueError):
                preferences.validate(dict(preferences.DEFAULT, levels={k: v}), i)

    def test_timeout(self):
        r = self.rig()
        r.put(
            168, 3
        )  # shorten the deadline for deterministic exercising of cancellation
        original = r.snapshot
        r.put(111, 9)
        r.advance(1)
        self.assertEqual(r.mode, "TUNING")
        r.advance(100)
        self.assertNotEqual(r.mode, "TUNING")
        self.assertEqual(r.snapshot, original)
        self.assertFalse(r.get(114))

    def test_mismatch(self):
        r = self.rig()
        r.prefs["alc"] = True
        r.put(111, 13)
        r.advance(70)
        r.pa = VirtualPA("fixture.pk2", 45, 0.5, 25)
        r.pa.bridge = True
        r.load = 50 + 0j
        r.p.port[5] = 0
        r.advance(1100)
        self.assertTrue(r.pa.output["bias"])
        r.load = 1000 + 0j
        r.advance(30)
        self.assertFalse(r.pa.output["bias"])
        self.assertTrue(r.info()["trip"] & 2)
        self.assertFalse(r.info()["PA"])
