"""Virtual EEPROM fault and rotation checks."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unified import Unified, new_workspace, transaction
from page_bus import BASE


class Journal(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = Path(d.name) / "watch"
        new_workspace(self.path, 7)
        self.r = r = Unified(self.path, True)
        r.frequency(14050)
        r.advance(160)

    def change(self, rate):
        return transaction(self.path, {"cat1": {"baud": rate}}, True)[2]

    def test_emergency(self):
        from state_backup import routes
        from unified import SPANS

        p = self.path.with_name("limited")
        new_workspace(p, 7, True)
        r = Unified(p, True)
        r.frequency(14050)
        r.advance(160)
        self.assertEqual(len(r.pages.aux), 128)
        for a in [131072, BASE + 128]:
            with self.assertRaises(ValueError):
                r.pages.loc(a)
        cfg = transaction(p, {"cat1": {"baud": 19200}}, True)[2]
        a = next(iter(routes(sorted({s[4] for s in SPANS[7]}))))
        with self.assertRaisesRegex(ValueError, "save interrupted"):
            r.persist(cfg[:a] + bytes([23, 81, 64]) + cfg[a + 3 :])
        self.assertFalse(r.pages.trace)
        self.assertEqual(transaction(p)[2], r.snapshot[2])

    def test_rotate(self):
        r = self.r
        for j in range(32):
            r.persist(self.change(9600 if j % 2 else 19200))
            r.advance(100)
        wear = [v for k, v in r.pages.wear.items() if k >= BASE]
        self.assertEqual(sorted(wear), [2] * 16 + [4] * 16)
        self.assertEqual(r.pages.stats["target"], 32)
        self.assertEqual(r.pages.stats["journal"], 96)
        r.persist(r.snapshot[2])
        self.assertEqual(r.pages.stats["target"], 32)

    def test_corrupt(self):
        r = self.r
        r.stage_local(self.change(19200), "SAVED")
        for _ in range(200):
            r.step()
            if r.pages.stats["target"]:
                break
        self.assertEqual(r.pages.stats["target"], 1)
        _, a, head = r.pages.trace[0]
        self.assertGreaterEqual(a, BASE + 0x2100)
        r.pages.program(a, head[:25] + bytes([head[25] ^ 1]) + head[26:])
        with self.assertRaisesRegex(RuntimeError, "startup inhibited"):
            Unified(self.path, True)
        r.pages.program(a, head)
        self.assertEqual(Unified(self.path, True).snapshot[2], r.snapshot[2])

    def test_ptt(self):
        r = self.r
        before = r.snapshot[2]
        r.stage_local(self.change(19200), "SAVED")
        for _ in range(200):
            r.step()
            if r.pages.pending and r.pages.pending[1] < BASE:
                break
        self.assertIsNotNone(r.pages.pending)
        r.p.port[5] = 0
        r.advance(130)
        self.assertEqual(r.notice, "Save aborted")
        self.assertEqual(transaction(self.path)[2], before)
        self.assertEqual(r.m.ee, before)
