"""2K module differential network. No fitted transformer data assumed."""

from math import pi


def transfer(khz, rin=6, rout=12, turns=None, leak_nh=0, mag_uh=None, crss=15):
    if (
        min(khz, rin, rout) <= 0
        or leak_nh < 0
        or (mag_uh is not None and mag_uh <= 0)
        or not 0 <= crss <= 220
    ):
        raise ValueError()
    s = 2j * pi * 1000 * khz
    # Voltages are differential across TR1 secondary, gates and drains.
    # C12/13, C14/15. Each end has 94 nF.
    yg = s * 47e-9
    yd = 1 / (2 / (3 / 15 + 1 / 10) + 1 / (s * 141e-9))
    ym = s * crss * 1e-12 / 2
    yl = 1 / (rout + 2 / (s * 124e-9))
    yf = 0 if turns is None else 1 / (30 + s * leak_nh * 1e-9)
    n = turns or 0
    a = 1 / rin + s * 150e-12 + yg + yf
    b = yg + yd + s * (350 - crss) * 1e-12 / 2 + ym
    c = yl + s * (220 - crss) * 1e-12 / 2 + ym + n * n * yf
    if mag_uh is not None:
        c += 1 / (s * mag_uh * 1e-6)
    # Eliminate gate node then drain. Unit open-circuit Thevenin voltage.
    mutual = -n * yf - yg * ym / b
    cc = c - ym * ym / b
    vi = (1 / rin) / (a - yg * yg / b - mutual * mutual / cc)
    vo = -mutual * vi / cc
    vg = (yg * vi + ym * vo) / b
    delivered = abs(vo) ** 2 * yl.real
    dissipated = abs(vi - n * vo) ** 2 * yf.real + abs(vg) ** 2 * yd.real
    if abs(delivered + dissipated - (vi.real - abs(vi) ** 2) / rin) > 1e-10:
        raise ArithmeticError("power balance")
    return 4 * rin * delivered


def sweep():
    for z in (6, 12, 24):
        for n in (None, 0, 0.25, 0.5, 1, -0.5, -1):
            for leak, mag in ((0, None), (100, 1)):
                yield (
                    ("open" if n is None else n, z, leak, mag),
                    transfer(7140, rout=z, turns=n, leak_nh=leak, mag_uh=mag),
                )


if __name__ == "__main__":
    import csv
    import sys
    from itertools import groupby

    from alc_routes import trial

    with open(sys.argv[1]) as f, open(sys.argv[2], "w", newline="") as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow(
            "build turns rout leakage_nH magnetizing_uH off_W overlaps groups".split()
        )
        for name, g in groupby(csv.DictReader(f), lambda x: x["build"]):
            if name.endswith("pk1"):
                _, data = trial(list(g), list(sweep()))
                for model, key, *rest in data:
                    w.writerow([model, *key, *rest])
