"""Single evolving thermal plant, periodic virtual resets, no device I/O."""

from continuous_radio import (
    Unified,
    VirtualPA,
    transaction,
    new_workspace,
    response,
    uart,
    Path,
    sys,
    csv,
    time,
    before_name,
)
from rf_guard import Exciter
from timed_board import Timing
from random import Random


def run(path, seconds):
    path.mkdir(exist_ok=False)
    db = path / "trial.sqlite"
    new_workspace(db, 7)
    r = Unified(db, True)
    base = transaction(db)[:3]
    pa = VirtualPA(before_name(), 8, 0.5, 25)
    pa.bridge = True
    rng = Random(146)
    elapsed = 0
    start = time.monotonic()

    def connect():
        r.pa = pa
        r.suppression = Exciter()
        for m in (r.m, r.p):
            m.timing = Timing(m)

    def advance(ms, f):
        nonlocal elapsed
        while ms > 0:
            n = min(ms, 200)
            for port, fr in enumerate([7140, f]):
                r.p.rx[port].extend(response("ICOM", fr))
            r.advance(n)
            elapsed += n
            ms -= n
            assert not r.info()["PA"] and not r.info()["overlap_count"]

    connect()
    with (path / "progress.csv").open("x", newline="") as out:
        w = csv.writer(out)
        w.writerow(
            [
                "cycle",
                "seconds",
                "wall_s",
                "khz",
                "event",
                "temperature",
                "revision",
                "state",
            ]
        )
        cycle = 0
        while elapsed < seconds * 1000:
            f = (14060, 7140, 18100, 28400)[cycle % 4]
            target = (7140, 18100, 28400, 14060)[cycle % 4]
            pa.cooling = rng.uniform(0.35, 0.85)
            advance(300, f)
            assert r.mode == "STANDBY" and r.get(108) == f, (cycle, r.info())
            old = base
            uart(r, 4)
            advance(180, f)
            base = transaction(db)[:3]
            changed = [k for k, (a, b) in enumerate(zip(old[2], base[2])) if a != b]
            assert len(changed) <= 1 and all(
                0x8100 <= k < 0x8118
                and k % 2
                and not ((old[2][k] ^ base[2][k]) & ~0x30)
                for k in changed
            ), changed
            event = "normal"
            if cycle % 5 == 0:
                uart(r, 9)
                advance(40, f)
                assert r.mode == "TUNING"
                r.carrier = False
                advance(100, f)
                r.carrier = True
                assert r.mode == "STANDBY"
                event = "carrier_loss"
            uart(r, 13)
            r.p.port[5] = 0
            advance(1100, f)
            assert r.mode == "TX" and pa.output["watts"] > 0, r.info()
            uart(r, 144)
            if cycle % 12 in (1, 2, 3):
                kind = cycle % 12
                advance(rng.randint(2, 70), f)
                if kind == 1:
                    event = "trip"
                    r.forced = rng.choice((1, 2))
                    r.apply_pins()
                    r.forced = 0
                    r.apply_pins()
                    r.advance(3)
                    assert r.mode == "FAULT"
                elif kind == 2:
                    event = "watchdog"
                    rng.choice([r.p, r.m]).dispatch.stalled = True
                    r.advance(6)
                    assert r.mode == "FAULT"
                else:
                    event = "brownout"
                r.p.port[5] = 4096
                r.reset("brownout" if kind == 3 else None)
                connect()
                advance(250, target)
            else:
                advance(200, target)
                assert (
                    r.mode == "HOLD" and r.get(130) == 4 and not pa.output["watts"]
                ), r.info()
                r.p.port[5] = 4096
                advance(100, target)
                assert r.mode == "OPERATE", r.info()
                uart(r, 13)
            advance(200, target)
            uart(r, 128)
            assert (
                r.mode == "STANDBY"
                and bytes(r.m.ee) == base[2]
                and transaction(db)[:3] == base
            ), (r.info(), bytes(r.m.ee) == base[2], transaction(db)[:3] == base)
            cycle += 1
            w.writerow(
                [
                    cycle,
                    elapsed / 1000,
                    round(time.monotonic() - start, 2),
                    target,
                    event,
                    pa.output["temp"],
                    r.snapshot[1],
                    r.mode,
                ]
            )
            out.flush()
            for m in (r.m, r.p):
                for t in m.tx:
                    t.clear()
            r.contacts.history.clear()
            r.rf_monitor.events.clear()
    (path / "PASS.txt").write_text(
        f"{cycle} cycles, {elapsed / 1000} s of scheduled dwell, only validated antenna slot changes."
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), float(sys.argv[2]))
