import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from dynamic import trial, persistent, build, locate
from settings_store import create, update, SIZE


def setUpModule():
    build()


class Dynamic(unittest.TestCase):
    def test_memory(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "lab.db"
            image = bytearray([255]) * SIZE
            image[156] = 61
            create(path, 6, bytes(image))
            kw = dict(bank=1, ant=6, f=5487)
            missing, n = persistent(path, recall=True, **kw)
            self.assertEqual((missing["ok"], n), (0, 0))
            row, n = persistent(path, **kw)
            self.assertEqual((row["address"], row["writes"], n), ("0x1d039", 3, 1))
            for recall in [True, False]:
                row, n = persistent(path, recall=recall, **kw)
                self.assertEqual((row["ok"], row["writes"], n), (1, 0, 1))
            original = update(path)
            for event in [
                "bank",
                "antenna",
                "drift",
                "link",
                "drop",
                "ptt",
                "slow",
                "stuck",
                "late-loss",
            ]:
                row, n = persistent(path, event=event, **kw)
                self.assertFalse(row["ok"], event)
                self.assertEqual(original, update(path))

    def test_hold(self):
        self.assertEqual(locate(24, 14050, 0, 1), 0x104DB)
        self.assertEqual(locate(6, 14050, 0, 1), 0x104DE)
        for f, prior, slot in [
            (14050, 73, 73),
            (14060, 73, 74),
            (14049, 74, 74),
            (14039, 74, 73),
        ]:
            self.assertEqual(trial(f=f, previous=prior)[0]["slot"], slot)

    def test_identity(self):
        for identity, ok in [(13, 0), (23, 1), (99, 0)]:
            row, _ = trial(id=0, identity=identity, z=200 + 0j)
            self.assertEqual(row["ok"], ok)
            if not ok:
                self.assertFalse(row["writes"])
