"""Host C tests. Set SPE_TUNER_LIB to an absolute built library."""

import os, ctypes as ct, unittest
from atu_restart import process, Point, Probe, library
from atu_trials import cases

DLL = os.getenv("SPE_TUNER_LIB")


@unittest.skipUnless(DLL, "build tuner_search.c and set SPE_TUNER_LIB")
class Retry(unittest.TestCase):
    def test_threshold(self):
        lib = library(DLL)
        for l in [0, 2, 127]:
            self.assertEqual(lib.tune_actions(l, 2100, 100), 0)
            self.assertEqual(lib.tune_actions(l, 2100, 101), 2)
            self.assertEqual(lib.tune_actions(l, 2100, 420), 2)
            self.assertEqual(lib.tune_actions(l, 2100, 421), 1)
        self.assertLess(lib.tune_actions(0, 0, 0), 0)

    def test_abort_and_tie(self):
        lib = library(DLL)
        lib.retry_poor.argtypes = [
            ct.c_int,
            ct.POINTER(Point),
            Probe,
            ct.POINTER(Point),
        ]
        start = Point(2, 99, 1, 40)
        end = Point()
        history = []

        def abort(*state):
            history.append(state)
            return -1 if len(history) == 4 else 40

        self.assertEqual(
            lib.retry_poor(14050, ct.byref(start), Probe(abort), ct.byref(end)), -1
        )
        self.assertEqual(len(history), 4)
        count = lib.retry_poor(
            14050, ct.byref(start), Probe(lambda *p: 40), ct.byref(end)
        )
        self.assertTrue(1 < count <= 115)
        self.assertEqual((end.l, end.c, end.side), (2, 99, 1))

    def test_misses(self):
        for k, seed, z in cases():
            if k not in (
                "g55_45_701",
                "g62_45_701",
                "g62_105_701",
                "g62_165_702",
                "tr-701",
            ):
                continue
            for noise, s in [("nominal", seed)] + (
                [("stress", 905)] if k == "g62_105_701" else []
            ):
                with self.subTest(case=k, noise=noise):
                    r = process((DLL, k, 14050, z, noise, s, 0.03))
                    self.assertEqual(r["revised_retry"], int(k != "tr-701"))
                    if k == "tr-701":
                        self.assertEqual(r["revised_fine"], 0)
                    self.assertLess(r["revised"], 1.5)
                    self.assertLess(r["scalar"], 1.5)
