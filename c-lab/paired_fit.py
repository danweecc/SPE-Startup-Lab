"""Virtual ADC and passive load driven by actual I2C words from CPU1."""

import csv, sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from run import Bench, SIM, build
from fit_bench import calibrate
from atu_restart import trials
from scalar_fit import probes
from reference_tune import MatchedDetector, PROFILES, Network
from plant import counts, gamma, swr


def play(task):
    (key, f, z, profile, seed, tol), cal = task
    b = Bench()
    b.scope = None
    b.freq(f)
    b.m.c.put(SIM + 28, 3)
    if cal:
        x, y = calibrate(f, seed, tol, profile, *probes(f)[:2])
        b.m.c.put(SIM + 96, x)
        b.m.c.put(SIM + 100, y)
    b.setptt(True)
    net = Network(seed if tol == 0.08 else 701, tol)
    det = MatchedDetector(seed, *PROFILES[profile])
    fw, rv = counts(z, 10)
    b.m.adc[2:4] = [fw, round(rv / 1.11)]
    history = []
    start = None
    before = bytes(b.m.ee)
    for tick in range(8000):
        status = b.m.c.get(SIM + 32)
        if status == 2 or b.m.report()["fault"]:
            break
        if status:
            if start is None:
                start = tick
            bus = b.m.i2c.decode()
            assert bus["C_IN"] + bus["C_OUT"] == 1
            p = bus["L"], bus["C"], bus["C_IN"]
            if not history or history[-1] != p:
                history.append(p)
                seen = net(f, z, *p)
            b.m.adc[:2] = det.sample(10, gamma(seen), 0.5)
        b.advance(18000, True)
        assert not (b.m.c.get(0x118) or b.p.c.get(0x118))
    assert start is not None and tick < 7999
    ok = status == 2
    assert b.m.ee[:768] == before[:768] and b.m.ee[771:] == before[771:]
    if ok:
        l, c, s = history[-1]
        assert list(b.m.ee[768:771]) == [l, c & 255, (c >> 8) | (s << 6)]
        assert not b.p.report()["fault"] and not b.m.report()["fault"]
    else:
        assert not b.m.changes
    return dict(
        case=key,
        kHz=f,
        profile=profile,
        seed=seed,
        tol=tol,
        reference=int(cal),
        fault=b.m.report()["fault"],
        ms=(tick - start) * 0.5,
        windows=b.m.c.get(SIM + 80),
        changes=len(history) - 1,
        writes=len(b.m.changes),
        bare=swr(z),
        final=swr(seen) if ok else None,
        spi=b.m.report()["good"],
    )


if __name__ == "__main__":
    build()
    tasks = [(t, c) for t in trials(Path(sys.argv[1])) for c in (False, True)]
    with (
        ProcessPoolExecutor(int(sys.argv[3])) as pool,
        open(sys.argv[2], "w", newline="") as f,
    ):
        for i, row in enumerate(pool.map(play, tasks, chunksize=3)):
            if not i:
                print(row, flush=True)
                w = csv.DictWriter(f, fieldnames=row)
                w.writeheader()
            w.writerow(row)
            if i % 50 == 0:
                f.flush()
