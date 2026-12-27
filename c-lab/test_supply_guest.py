"""Test offline diagnostic transfers without vendor images."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from build import build
from settings import SIM
from unified import Unified, new_workspace


class Diagnostic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build(watch=True)

    def test_virtual_only(self):
        for idx, model in ((5, 2), (7, 1), (6, 1), (25, 1)):
            with self.subTest(idx=idx), TemporaryDirectory() as td:
                db = Path(td) / "virtual.db"
                new_workspace(db, idx)
                r = Unified(db, True)
                r.advance(100)
                r.m.c.put(SIM + 951 * 4, 1)
                r.advance(20)
                self.assertEqual(r.m.pots, [None, None])
                for c in [r.m, r.p]:
                    for k, v in [
                        (950, 0x53504500 + model),
                        (956, 50),
                        (957, 95),
                        (951, 2),
                    ]:
                        c.c.put(SIM + k * 4, v)
                    c.adc[0] = 85
                    c.adc[8] = 166
                r.p.adc[1:3] = [480, 22]
                r.advance(40)
                self.assertEqual(r.m.pots, [50, None if model == 2 else 95])
                self.assertEqual([r.get(33), r.get(34)], [480, 22])
                self.assertEqual(r.get(953), 85)
                self.assertEqual(r.get(955), 166)
                self.assertEqual(r.p.c.get(SIM + 953 * 4), 85)
                self.assertEqual(r.p.c.get(SIM + 954 * 4), 166)
                self.assertEqual(r.p.lines[5] & 1, int(model == 1))
                self.assertEqual(r.m.lines[5] & 2, 2)
                self.assertEqual(r.p.i2c.chips[33].reg[20:22], [50, 95])
                self.assertEqual(r.p.i2c.chips[33].reg[:2], [255, 255])


if __name__ == "__main__":
    unittest.main()
