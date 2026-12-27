"""Paired replacement guests. No proprietary images or external transports."""

import tempfile, unittest
from pathlib import Path
from settings import catalog, SIM, build, defaults, create, table, guest, transaction
from settings_lab import Pair
from cat_compare import response


def setUpModule():
    build(watch=True)


def advance(pair, ms):
    for _ in range(ms * 2):
        pair.step()


class Standby(unittest.TestCase):
    def test_serial_guards(self):
        from settings import choices, edit_image
        from cat_compare import scenarios

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            img = edit_image(7, defaults(7), {"cat1": {"civ": 75}})[0]
            create(root / "icom", 7, img)
            r = Pair(None, root / "icom")
            r.p.rx[1].extend(response("ICOM", 14055))
            advance(r, 270)
            self.assertEqual(r.m.c.get(SIM + 140), 0)
            self.assertIn(bytes.fromhex("fefe4be003fd"), bytes(r.p.tx[1]))
            r.p.rx[1].extend(response("ICOM", 14055).replace(b"\xa4", b"K"))
            advance(r, 20)
            self.assertEqual(r.m.c.get(SIM + 140), 14055)
            patch = next(
                x for x in choices(7) if x["radio"] == "KENWOOD" and x["bit7"] == "1"
            )
            img = edit_image(
                7, list(scenarios(7))[1][1], {"cat1": {"option": patch["option"]}}
            )[0]
            create(root / "ascii", 7, img)
            r = Pair(None, root / "ascii")
            r.p.rx[1].extend(b"FA00014050000;")
            r.p.rx[0].extend(b"FA007100000;")
            advance(r, 270)
            self.assertFalse(r.p.tx[1])
            self.assertEqual(r.m.c.get(SIM + 140), 14050)
            self.assertEqual(r.m.c.get(SIM + 144), 0)
            r.p.rx[0].extend(b"FA07100000;")
            advance(r, 10)
            self.assertEqual(r.m.c.get(SIM + 144), 7100)

    def test_all_routes(self):
        for i in range(len(catalog())):
            with self.subTest(i=i), tempfile.TemporaryDirectory() as d:
                path = Path(d) / "a.sqlite"
                image = bytearray(defaults(i))
                rows = table(
                    "atu-ranges-29.csv" if i < 29 else "atu-ranges-extra.csv", i
                )
                entry = next(
                    x for x in rows if int(x["low"]) <= 14055 <= int(x["high"])
                )
                s = int(entry["selector"])
                addr = 65536 + (
                    1024 + 3 * s if s < 256 else 8192 + 2048 + 3 * (s - 256)
                )
                image[addr : addr + 3] = bytes([62, 45, 65])
                create(path, i, bytes(image))
                pair = Pair(None, path)
                m, p = pair.m, pair.p
                p.rx[1].extend(response("ICOM", 14055))
                advance(pair, 110)
                self.assertEqual(m.c.get(SIM + 140), 14055)
                self.assertEqual(m.state, "READY")
                self.assertEqual(m.report()["band"], 6)
                dec = m.i2c.decode()
                self.assertEqual(
                    [dec[k] for k in ("L", "C", "C_IN", "C_OUT", "ant_mask")],
                    [62, 301, 1, 0, 0],
                )
                trace = len(m.i2c.frames)
                m.c.put(SIM + 4, int(entry["hold_high"]))
                advance(pair, 30)
                self.assertEqual(len(m.i2c.frames), trace)
                p.port[5] = 0
                advance(pair, 10)
                m.c.put(SIM + 4, 7100)
                advance(pair, 90)
                self.assertEqual(len(m.i2c.frames), trace)
                m.adc[2:5] = [160, 32, 40]
                p.port[5] = 4096
                advance(pair, 110)
                self.assertEqual(len(m.i2c.frames), trace)
                self.assertIn("0050 W", m.screen()[2])
                m.rx[1].extend(bytes.fromhex("555555019090"))
                advance(pair, 2)
                packet = bytes(m.tx[1][-76:])
                self.assertIn(b"0050,01.50,01.66,48.0", packet)
                self.assertEqual(
                    sum(packet[4:71]), int.from_bytes(packet[71:73], "little")
                )
                m.adc[2:5] = [0, 0, 0]
                advance(pair, 70)
                self.assertEqual(m.state, "READY")
                self.assertEqual(m.report()["band"], 4)
                self.assertEqual((m.report()["l"], m.report()["c"]), (0, 0))
                m.c.put(SIM + 4, 14055)
                advance(pair, 10)
                m.port[0] = 0
                trace = len(m.i2c.frames)
                advance(pair, 90)
                self.assertEqual(m.state, "FAULT")
                self.assertEqual(len(m.i2c.frames), trace)
                self.assertEqual(m.ee, image)
                self.assertEqual(transaction(path)[1], 0)

    def test_unassisted_key_save(self):
        for i in range(len(catalog())):
            m = guest(i, defaults(i))
            m.c.put(SIM + 228, 1)
            for _ in range(18):
                m.step(18000)
            for key in [17, 17, 16, 17, 17]:
                m.c.put(SIM + 8, key)
                m.step(18000)
                m.c.put(SIM + 8, 0)
                m.step(18000)
            for _ in range(42):
                m.step(18000)
            self.assertEqual(m.c.get(SIM + 232), 1)
            self.assertTrue(m.ee[1] & 2)
            self.assertEqual(len(m.changes), 1)
