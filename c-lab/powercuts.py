"""Seeded torn-write and re-interrupted recovery campaign, offline only."""

import json, random, argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import settings
from page_bus import Bus, boot, BASE
from unified import Unified, new_workspace, transaction, create, SPANS
from state_backup import routes


class Cut(Exception):
    pass


def run(task):
    i, seed, *options = task
    emergency = bool(options and options[0])
    internal = len(options) > 1 and options[1]

    def enable(path):
        from durable_loader import session

        with session(path) as db:
            db.execute("CREATE TABLE internal_u3(version INTEGER)")

    rng = random.Random(seed * 100 + i)
    with TemporaryDirectory() as root:
        p = Path(root) / "unit"
        new_workspace(p, i, emergency)
        if internal:
            enable(p)
        r = Unified(p, True)
        r.frequency(14050)
        r.advance(160)
        old = r.snapshot[2]
        cfg = transaction(p, {"cat1": {"baud": 19200}}, True)[2]
        slots = sorted({s[4] for s in SPANS[i]})
        addresses = list(routes(slots))
        a = rng.choice([x for x in addresses if x % 64 < 62])

        def tune(data):
            return data[:a] + bytes([23, 81, 64]) + data[a + 3 :]

        cases = 0
        retries = 0
        stats = {}
        for label, new in [("config", cfg), ("atu", tune(cfg)), ("both", old)]:
            if emergency and label == "both":
                break
            before = r.snapshot
            r.pages.trace.clear()
            if internal:
                from page_bus import RESERVE

                image = bytearray(new)
                image[RESERVE] = before[2][RESERVE]
                new = bytes(image)
            r.persist(new)
            trace = r.pages.trace[:]
            stats[label] = len(trace)
            assert trace[-1][1] >= BASE and trace[-1][2] == bytes([255]) * 64
            for j, (_, addr, data) in enumerate(trace):
                for prefix in (0, rng.randrange(1, 64), 64):
                    q = Path(root) / str(cases)
                    create(q, i, before[2])
                    if internal:
                        enable(q)
                    if emergency:
                        from page_bus import limit_journal

                        limit_journal(q)
                    # Preserve generation for both slot selection and header validation.
                    from durable_loader import session
                    from settings_store import save

                    if before[1]:
                        with session(q) as db:
                            save(db, i, before[1], before[2])
                    from settings import guest

                    bus = Bus(q, i, before[1])
                    bus.attach(guest(i, before[2]))
                    for _, k, d in trace[:j]:
                        bus.program(k, d)
                    if prefix:
                        bus.program(addr, data[:prefix])
                    expected = (
                        new if j == len(trace) - 1 and prefix == 64 else before[2]
                    )
                    # Interrupt recovery once, at either a restored target or marker.
                    cut_at = rng.choice([0, 1])

                    def interrupt(m, b, tick):
                        if b.pending and len(b.trace) == cut_at:
                            b.cut(rng.randrange(1, 64))
                            raise Cut

                    try:
                        boot(q, transaction(q), stimulus=interrupt)
                    except Cut:
                        retries += 1
                    result = boot(q, transaction(q))
                    if internal:
                        image = bytearray(expected)
                        image[RESERVE] = result[2][RESERVE]
                        expected = bytes(image)
                        assert result[2][0xC040:0xC080] == bytes([255]) * 64
                        assert all(
                            result[2][a : a + 64] == bytes([255]) * 64
                            for a in range(0xE140, 0xE900, 128)
                        )
                    assert result[2] == expected, (i, label, j, prefix)
                    assert transaction(q)[2] == expected
                    cases += 1
        return dict(
            profile=i, seed=seed, cases=cases, recovery_cuts=retries, programs=stats
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    group = p.add_mutually_exclusive_group()
    group.add_argument("--emergency", action="store_true")
    group.add_argument("--internal", action="store_true")
    p.add_argument("--rounds", type=int, default=1, help="0 runs until interrupted")
    p.add_argument("--seed", type=int, default=2027)
    p.add_argument("--workers", type=int, default=4)
    args = p.parse_args()
    if args.rounds < 0:
        p.error("negative rounds")
    with ProcessPoolExecutor(args.workers) as pool:
        n = 0
        while not args.rounds or n < args.rounds:
            for row in pool.map(
                run,
                [(i, args.seed + n, args.emergency, args.internal) for i in range(37)],
            ):
                print(json.dumps(row), flush=True)
            n += 1
