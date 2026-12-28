"""Is additional 50-ohm calibration useful? Virtual units only."""

import csv, sys
import numpy as np

from rf_network import Network, CAPS
from detector import Detector, PROFILES


class Unit(Network):
    def __init__(self, seed, replaced=False):
        super().__init__(seed, 0.08)
        rng = np.random.default_rng(seed)
        self.stray = rng.uniform(3, 7) * 1e-12
        self.ql = rng.uniform(90, 150)
        self.qc = rng.uniform(350, 650)
        self.ohms = rng.uniform(0.006, 0.035, 17)
        if replaced:
            self.ohms[::3] = rng.uniform(0.035, 0.075, 6)

    def components(self, f, l, c):
        w = 2 * np.pi * f * 1000
        xl = w * sum(v for i, v in enumerate(self.l) if l >> i & 1)
        a = complex(
            xl / self.ql
            + sum(r for i, r in enumerate(self.ohms[:7]) if not l >> i & 1),
            xl,
        )
        b = 1j * w * self.stray
        for i, cap in enumerate(self.c):
            if c >> i & 1:
                x = 1 / (w * cap)
                b += 1 / complex(self.ohms[i + 7] + x / self.qc, -x)
        return a, b


def design():
    for f in (1850, 3700, 7100, 10120, 14050, 18120, 21200, 24940, 28500):
        for i in range(18):
            yield f, 1 << i if i < 7 else 0, 1 << (i - 7) if 7 <= i < 17 else 0, 0
        for l, c in [(2, 16), (8, 64), (16, 128), (32, 256), (64, 512)]:
            for side in [0, 1]:
                yield f, l, c, side


def read(unit, seed, profile):
    det = Detector(seed, *PROFILES[profile])
    for f, l, c, side in design():
        z = unit(f, 50, l, c, side)
        rho = abs((z - 50) / (z + 50))
        samples = [det.sample(10, rho, 0.5) for _ in range(150)]
        fw, rv = map(sum, zip(*samples[31::2]))
        yield rv / fw


def fit(obs):
    from scipy.optimize import least_squares

    f, l, c, side = np.array(list(design())).T
    w = 2 * np.pi * f[:, None] * 1000
    on = (l[:, None] >> np.arange(7)) & 1
    caps = (c[:, None] >> np.arange(10)) & 1

    def residual(p):
        xl = (on * w * p[:7] * 1e-9).sum(1)
        a = (1j + 1 / p[35]) * xl + ((1 - on) * p[17:24]).sum(1) * 0.001
        y = (caps / (p[24:34] * 0.001 + (1 / p[36] - 1j) / (w * p[7:17] * 1e-12))).sum(
            1
        ) + 1j * w[:, 0] * p[34] * 1e-12
        z = np.where(side, a + 1 / (0.02 + y), 1 / (1 / (50 + a) + y))
        return abs((z - 50) / (z + 50)) - obs

    base = np.r_[50 * 2 ** np.arange(7), CAPS, [18] * 17, 5, 120, 500]
    lo = base * 0.75
    hi = base * 1.25
    lo[17:] = [0] * 17 + [0, 60, 200]
    hi[17:] = [100] * 17 + [12, 200, 900]
    x = least_squares(
        residual, base, bounds=(lo, hi), x_scale=base, max_nfev=100, gtol=1e-12
    )
    return x.x


def study(path):
    with open(path, "w", newline="") as out:
        w = csv.writer(out)
        w.writerow(
            [
                "unit",
                "profile",
                "part",
                "actual",
                "fit",
                "absolute_error",
                "percent_error",
            ]
        )
        for seed in (701, 906, 1103):
            unit = Unit(seed)
            truth = np.r_[
                np.array(unit.l) * 1e9,
                np.array(unit.c) * 1e12,
                unit.ohms * 1000,
                unit.stray * 1e12,
                unit.ql,
                unit.qc,
            ]
            for profile in ("nominal", "stress"):
                p = fit(list(read(unit, seed + 3000, profile)))
                for i, (a, b) in enumerate(zip(truth, p)):
                    name = ["L_nH", "C_pF", "L_mOhm", "C_mOhm", "stray_pF", "QL", "QC"][
                        sum(i >= n for n in [7, 17, 24, 34, 35, 36])
                    ]
                    w.writerow(
                        [
                            seed,
                            profile,
                            name + str(i),
                            a,
                            b,
                            abs(a - b),
                            100 * abs(a - b) / a,
                        ]
                    )


if __name__ == "__main__":
    study(sys.argv[1])
