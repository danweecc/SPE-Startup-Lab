import json
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

from atu_batch import allocate, token
from atu_confirm import extra
from atu_merge import received, oracle, NET
from atu_trials import cases, F, Z
from plant import swr


class Study(unittest.TestCase):
    def test_allocation(self):
        tasks = allocate([1, 1, 1, 1])
        self.assertEqual(
            [
                sum(i == j and k.startswith("g") for i, (k, *_) in tasks)
                for j in range(4)
            ],
            [60] * 4,
        )
        self.assertEqual(len({x[0] for x in [*cases(), *extra()]}), 580)
        self.assertEqual(sum(i == 0 for i, _ in allocate([3, 1])), 330)
        with self.assertRaises(ValueError):
            allocate([0])

    def test_receipts(self):
        with TemporaryDirectory() as t:
            root = Path(t)
            a = root / "a.json"
            value = dict(
                token=token(),
                rows=[
                    [
                        "tr-701",
                        9,
                        11571,
                        200,
                        384,
                        1.1216,
                        1.1213,
                        9,
                        60,
                        1,
                        "state-exit",
                        114,
                    ]
                ],
            )
            a.write_text(json.dumps(value))
            self.assertEqual(set(received(root)), {"tr-701"})
            b = root / "b.json"
            b.write_text(a.read_text())
            with self.assertRaises(ValueError):
                received(root)
            b.write_text(json.dumps(dict(value, token="wrong")))
            with self.assertRaises(ValueError):
                received(root)

    def test_reference(self):
        score, l, c, side = oracle(Z)
        self.assertEqual((l, c, side), (10, 60, 1))
        self.assertAlmostEqual(score, 1.029258, 6)
        self.assertAlmostEqual(swr(NET(F, Z, 9, 60, 1)), 1.1216, 4)
