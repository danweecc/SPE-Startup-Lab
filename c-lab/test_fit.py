import unittest
from fit_bench import Runner, compile_fit
from plant import gamma


class Estimator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compile_fit()
        cls.cpu = Runner()

    def test_known_loads(self):
        for load in (50, 25 - 20j, 80 + 25j, 15 + 5j, 100 - 40j):
            for h in (0, 0.022, 0.045, 0.07):
                values = []
                for x, b in [(0, h), (0.7, h), (0.7, h + 0.7)]:
                    seen = 1 / (1 / (load + 50j * x) + 1j * b / 50)
                    values.append(round(10000 * gamma(seen)))
                for mode in ["fit_integer", "fit_float"]:
                    z, _, seeds, _ = self.cpu.solve(
                        [*values, 7000, 7000, round(10000 * h)], 14050, mode
                    )
                    self.assertAlmostEqual(abs(z - load), 0, delta=0.6)
                    self.assertLessEqual(len(seeds), 4)
                    for i, j, k in seeds:
                        self.assertTrue(
                            0 <= i <= 127 and 0 <= j <= 1023 and k in (0, 1)
                        )

    def test_invalid(self):
        for mode in ["fit_integer", "fit_float"]:
            for values in (
                [9010, 100, 100, 7000, 7000, 0],
                [2000, 3000, 4000, 0, 7000, 0],
                [100, 100, 100, 7000, 7000, 701],
            ):
                self.assertIsNone(self.cpu.solve(values, 14050, mode)[0])
