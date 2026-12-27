"""Offline tests against the combined replacement guests."""

from test_unified import (
    Unified,
    CombinedServer,
    new_workspace,
    Path,
    TemporaryDirectory,
    transaction,
    uart,
)
import unittest


class Replay(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.s = CombinedServer(0, True)
        self.addCleanup(self.s.close)

    def pair(self, i=6):
        p = self.dir / str(i)
        new_workspace(p, i)
        r = Unified(p, True)
        r.frequency(14050)
        r.advance(110)
        self.assertEqual(r.mode, "STANDBY")
        return r

    def cmd(self, r, command, **kw):
        return self.s.request(r, dict(action="control", command=command, **kw))

    def test_scopes(self):
        for i, scope in [(4, 1), (6, 0)]:
            r = self.pair(i)
            uart(r, 1)
            r.advance(110)
            self.assertEqual((r.info()["scope"], r.info()["input"]), (scope, 2))
            uart(r, 9)
            r.advance(800)
            self.assertEqual(r.snapshot[1], 1)
            data = self.s.request(
                r,
                dict(action="atu_read", scope=scope, antenna=1, slot=r.info()["slot"]),
            )
            self.assertEqual(data["address"], r.get(100))
            self.assertIsNotNone(data["record"])

    def query(self, r, key):
        n = len(r.m.tx[1])
        r.send(bytes([85, 85, 85, 1, key, key]))
        r.advance(10)
        return bytes(r.m.tx[1][n:])

    def test_simulated_service(self):
        r = self.pair()
        before = transaction(r.path)[:3]
        self.assertIsNone(r.info()["rehearsal"])
        self.cmd(r, "rehearsal", on=True)
        for k in [0x85, 0x88, 0x89, 0x91, 0x92, 0x93]:
            self.assertEqual(self.query(r, k), b"")
        self.assertEqual(r.info()["rehearsal"], dict(cal=1, working=1111, saved=1111))
        self.assertEqual(self.query(r, 148)[4:6], (1111).to_bytes(2, "big"))
        self.cmd(r, "rehearsal", on=False)
        self.assertIsNone(r.info()["rehearsal"])
        self.assertEqual(before, transaction(r.path)[:3])
        self.assertEqual(bytes(r.m.ee), before[2])
        frame = bytes([85, 85, 85, 5, 148, 8, 2, 0, 192])
        checksum = sum(frame[4:]) & 255
        r.send(frame + bytes([checksum ^ 1]))
        r.advance(5)
        self.assertEqual(r.info()["display_ip"], "0.0.0.0")
        r.send(frame[:6])
        r.advance(2)
        r.send(frame[6:] + bytes([checksum]))
        r.advance(5)
        self.assertEqual(r.info()["display_ip"], "192.0.2.8")
        self.assertEqual(before, transaction(r.path)[:3])

    def test_reports(self):
        r = self.pair()
        r.put(121, 5)
        self.assertEqual(self.query(r, 129), bytes.fromhex("aa aa aa 02 fd 02 05 07"))
        serial = min(9999, int.from_bytes(r.snapshot[2][197:199], "little"))
        self.assertEqual(self.query(r, 148)[4:6], serial.to_bytes(2, "big"))
        table = self.query(r, 153)
        self.assertTrue(table.startswith(b"BAND,PWOUT-L") and table.endswith(b"\nS"))
        self.assertEqual(len(table.splitlines()), 14)
        self.assertIn(b"60m,,,", table)
        for code in [132, 133, 134, 135, 147]:
            self.assertEqual(self.query(r, code), b"")
        self.assertEqual(r.snapshot[1], 0)

    def test_cat_windows(self):
        from cat_compare import response

        r = self.pair()
        r.frequency(0)
        for khz, slot in [(14060, 74), (14049, 73), (14050, 74), (14040, 73)]:
            r.p.rx[1].extend(response("ICOM", khz))
            r.advance(90)
            self.assertEqual(r.info()["slot"], slot)

    def test_2011_shared_edges(self):
        from cat_compare import response

        r = self.pair(24)
        r.frequency(0)
        for f, k in [
            (7099, 58),
            (7100, 59),
            (7101, 59),
            (7100, 59),
            (14050, 73),
            (14051, 74),
            (14050, 73),
        ]:
            r.p.rx[1].extend(response("ICOM", f))
            r.advance(100)
            self.assertEqual(r.info()["slot"], k)

    def test_commands(self):
        r = self.pair()
        for k in (0x82, 0x83):
            self.assertEqual(self.query(r, k), b"")
            self.assertEqual(r.info()["backlight"], k == 130)
        uart(r, 14)
        self.assertEqual(r.mode, "MENU")
        self.assertIn("CAT", " ".join(r.m.screen()))
        uart(r, 12)
        r.advance(105)
        for k in (6, 8, 5, 7):
            uart(r, k)
            r.advance(80)
            self.assertEqual(r.mode, "STANDBY")
            if k == 8:
                self.assertEqual(r.contacts.network[:2], (1, 1))
        for k, want in [(3, 18100), (2, 14150)]:
            uart(r, k)
            r.advance(120)
            self.assertEqual(r.info()["frequency"], want)
        self.assertEqual(r.snapshot[1], 0)

    def test_pa(self):
        r = self.pair()
        self.cmd(r, "pa", on=True, drive=22, temp=25, cooling=0.5)
        r.advance(1000)
        self.cmd(r, "operate")
        self.cmd(r, "ptt", on=True)
        r.advance(100)
        t = r.info()["model"]
        self.assertTrue(t["bias"] and t["alc"] > 0 and t["watts"] > 0)
        self.assertFalse(r.info()["PA"])
        table = self.query(r, 153)
        reported = int(table.splitlines()[6].split(b",")[1])
        self.assertAlmostEqual(reported, t["watts"], delta=1)
        self.cmd(r, "frequency", khz=7100)
        r.advance(30)
        self.assertEqual((r.mode, r.pa.output["watts"]), ("HOLD", 0))
        self.cmd(r, "ptt", on=False)
        r.advance(110)
        self.assertEqual(r.mode, "OPERATE")

    def test_simultaneous(self):
        r = self.pair()
        r.put(2, 4)
        uart(r, 13)
        r.put(2, 0)
        r.advance(100)
        self.assertEqual((r.mode, r.info()["antenna"]), ("STANDBY", 2))

    def test_protection(self):
        r = self.pair()
        for fault in ("link", "protect", "hot", "supply", "contact"):
            with self.subTest(fault=fault):
                if r.mode == "FAULT":
                    r.reset()
                    r.frequency(14050)
                    r.advance(120)
                if fault == "contact":
                    self.cmd(r, "fault", kind=fault)
                uart(r, 9)
                r.advance(40)
                if fault != "contact":
                    self.cmd(r, "fault", kind=fault)
                r.advance(200)
                self.assertEqual((r.mode, transaction(r.path)[1]), ("FAULT", 0))
                self.assertFalse(r.info()["PA"])

    def test_interrupted(self):
        r = self.pair()
        before = transaction(r.path)[2]
        uart(r, 9)
        r.advance(160)
        reboot = Unified(r.path, True)
        self.assertEqual(reboot.snapshot[2], before)
        reboot.m.ee[0x104DE:0x104E1] = bytes([255, 0, 255])
        reboot.frequency(14050)
        reboot.advance(110)
        self.assertEqual(reboot.contacts.network[:2], (0, 0))
        self.assertEqual(transaction(r.path)[2], before)
