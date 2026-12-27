"""Virtual CPU pair with changing input and per-unit relay delays. No device interface."""

import csv, sys, random, math
from pathlib import Path
from types import SimpleNamespace
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from run import SIM, Bench, build
from tune_tables import tables
from relay_bank import Contacts, Timing
from unit_cal import Unit, fit, read
from fit_bench import calibrate
from scalar_fit import probes
from reference_tune import MatchedDetector, PROFILES
from plant import counts, gamma, swr

SPANS, GUARDS = tables()


def locate(id, f, bank, ant, previous=None):
    rows = SPANS[id]
    slot = next(s for a, b, _, _, s in rows if a <= f <= b)
    if previous is not None and any(
        s == previous and u <= a and b <= v and u <= f <= v for a, b, u, v, s in rows
    ):
        slot = previous
    return (
        65536
        + 32768 * bank
        + (
            1024 * ant + 3 * slot
            if slot < 256
            else 8192 + 2048 * ant + 3 * (slot - 256)
        )
    )


@lru_cache(None)
def components(seed):
    return fit(list(read(Unit(seed), seed + 3000, "nominal")))


def trial(
    id=6,
    identity=61,
    f=14050,
    z=82.81448 + 27.41153j,
    bank=0,
    ant=1,
    previous=None,
    event="steady",
    seed=701,
    cal="two",
    image=None,
    recall=False,
    noise=701,
):
    bench = Bench()
    bench.scope = None
    m = bench.m
    if image is not None:
        m.ee[:] = image
    before = bytes(m.ee)
    bench.freq(f)
    bench.setptt(not recall)

    def put(i, v):
        m.c.put(SIM + 4 * i, v)

    def get(i):
        return m.c.get(SIM + 4 * i)

    put(7, 4)
    for i, v in enumerate(
        [id, identity, bank, ant, 0 if previous is None else previous + 1, int(recall)]
    ):
        put(26 + i, v)
    net = Unit(seed, event == "replacement")
    if not recall:
        l, c = probes(f)[:2]
        if cal == "full":
            p = components(seed)
            w = 2 * math.pi * f * 1000
            put(24, round(sum(p[i] for i in range(7) if l >> i & 1) * 1e-9 * w * 200))
            put(
                25,
                round(
                    sum(p[7 + i] for i in range(10) if c >> i & 1) * 1e-12 * w * 500000
                ),
            )
            put(33, round(p[34] * 1e-12 * w * 500000))
        elif cal == "two":
            x, y = calibrate(f, seed, 0.08, "nominal", l, c, Unit(seed))
            put(24, x)
            put(25, y)
    det = MatchedDetector(noise, *PROFILES["nominal"])
    contacts = Contacts()
    rng = random.Random(seed + int(event == "replacement") * 2000)
    for key in [
        prefix + str(i)
        for prefix, n in [("L", 7), ("C", 10), ("ANT", 6)]
        for i in range(n)
    ] + ["C_IN", "C_OUT"]:
        contacts.overrides[key] = Timing(
            rng.uniform(2, 10), rng.uniform(1, 6), rng.choice([0, 1, 2])
        )
    if event == "slow":
        contacts.overrides["C_OUT"] = Timing(22, 5, 2)
    if event == "stuck":
        contacts.stuck.add("C_OUT")
    filters = SimpleNamespace(coil=0)
    start = None
    last = None
    states = 0
    peak = 1
    unstable = 0
    elapsed = 0
    for tick in range(8800):
        if m.report()["fault"] or get(8) == 2:
            break
        if get(8):
            if start is None:
                start = tick
            elapsed = (tick - start) * 0.5
            if elapsed == 110:
                if event == "drift":
                    bench.freq(f + 1)
                if event == "bank":
                    put(28, 1 - bank)
                if event == "antenna":
                    put(29, ant % 6 + 1)
                if event == "link":
                    bench.link = False
                if event == "ptt":
                    bench.setptt(False)
            if event == "late-loss" and get(20) == 4 and get(39) == 3:
                bench.setptt(False)
            watts = 10
            if event == "ripple":
                watts = 10 + 4 * math.sin(elapsed * 0.07)
            if event == "drop" and 120 <= elapsed < 150:
                watts = 0
            if event == "step" and elapsed >= 110:
                watts = 5
            load = z
            if event == "load" and elapsed >= 240:
                load = 25 - 15j
            contacts.update(elapsed, m.i2c, filters)
            if contacts.actual.get("C_IN") and contacts.actual.get("C_OUT"):
                raise AssertionError("placement overlap")
            actual = contacts.network
            if actual != last:
                states += 1
                last = actual
            dirty = bool(contacts.pending) or any(
                contacts.actual.get(k, False) != v for k, v in contacts.command.items()
            )
            if dirty:
                unstable += 1
            put(32, int(dirty))
            i, j, h = actual
            seen = net(f, load, i, j if h is not None else 0, h or 0)
            peak = max(peak, swr(seen))
            m.adc[:2] = det.sample(watts, gamma(seen), 0.5)
            fw, rv = counts(load, watts)
            m.adc[2:4] = [fw, round(rv / 1.11)]
        bench.advance(18000, bench.link)
        if any(x.report()["permit"] for x in bench.boards):
            raise AssertionError("PA granted")
    else:
        raise RuntimeError("timeout")
    ok = get(8) == 2
    addr = get(36)
    if addr:
        assert addr == locate(id, f, bank, ant, previous), (addr, id, f, bank, ant)
        assert get(38) == GUARDS[id, identity]
    if not ok or recall:
        assert before == m.ee and not m.changes
    if ok:
        assert not dirty and h is not None and contacts.antenna == ant
        desired = (
            before[:addr]
            + bytes([i, j & 255, (j >> 8) | (h << 6)])
            + before[addr + 3 :]
        )
        assert desired == m.ee, (hex(addr), m.changes)
    return dict(
        id=id,
        identity=identity,
        limit=get(38),
        event=event,
        seed=seed,
        noise=noise,
        cal=cal,
        kHz=f,
        bank=bank,
        ant=ant,
        slot=get(37),
        address=hex(addr),
        ok=int(ok),
        fault=m.report()["fault"],
        ms=elapsed + 0.5,
        windows=get(20),
        states=states,
        moving_ms=unstable * 0.5,
        peak=peak,
        final=swr(seen) if ok else "",
        writes=len(m.changes),
    ), bytes(m.ee)


def persistent(path, recall=False, **args):
    from settings_store import update, checkpoint

    build_id, n, image, _ = update(path)
    state, data = trial(
        id=build_id, identity=image[156], image=image, recall=recall, **args
    )
    if state["ok"] and not recall and image != data:
        n = checkpoint(path, build_id, n, data)
    return state, n


def scenarios():
    for (i, h), lim in GUARDS.items():
        yield "guard", dict(id=i, identity=h, z=200 + 0j)
    for i in range(37):
        h = next(h for k, h in GUARDS if k == i)
        for bank in range(2):
            for ant in range(1, 7):
                yield "memory", dict(id=i, identity=h, bank=bank, ant=ant)
    for seed in (701, 906, 1103):
        for event in (
            "drift",
            "antenna",
            "bank",
            "ptt",
            "link",
            "drop",
            "late-loss",
            "stuck",
            "slow",
            "ripple",
            "step",
            "load",
            "replacement",
        ):
            yield "dynamic", dict(seed=seed, event=event)
        for f in (3610, 7032, 14050, 24954):
            for z in (82.81448 + 27.41153j, 25 - 15j, 35 + 16j, 110 - 23j):
                for cal in ("two", "full"):
                    yield "cal", dict(seed=seed, cal=cal, z=z, f=f)
    for f, previous in [
        (5487, None),
        (14050, 73),
        (14060, 73),
        (14049, 74),
        (14039, 74),
    ]:
        yield "edge", dict(f=f, previous=previous, bank=1, ant=6)


def exercise(task):
    group, kwargs = task
    row, data = trial(**kwargs)
    row.update(group=group, load=str(kwargs.get("z", 82.81448 + 27.41153j)), recalled=0)
    if group == "dynamic" and kwargs["event"] not in (
        "load",
        "ripple",
        "replacement",
        "step",
    ):
        assert not row["ok"] and row["writes"] == 0, row
    if group == "guard":
        assert (
            row["windows"] > 1
            if row["limit"] == 500
            else row["fault"] == 8 and row["windows"] == 1
        )
    if group in ("memory", "edge"):
        assert row["ok"], row
        second, _ = trial(**kwargs, image=data, recall=True)
        assert (
            second["ok"]
            and second["address"] == row["address"]
            and second["writes"] == 0
        )
        row["recalled"] = 1
    return row


if __name__ == "__main__":
    build()
    with (
        ProcessPoolExecutor(int(sys.argv[2])) as pool,
        open(sys.argv[1], "w", newline="") as stream,
    ):
        for i, row in enumerate(pool.map(exercise, scenarios(), chunksize=4)):
            if not i:
                writer = csv.DictWriter(stream, fieldnames=row)
                writer.writeheader()
            writer.writerow(row)
            if i % 25 == 0:
                stream.flush()
