"""Deterministic, offline dual-guest switching trials. No external control."""

from random import Random

from relay_trials import (
    Path,
    ProcessPoolExecutor,
    SimpleNamespace,
    TemporaryDirectory,
    Unified,
    VirtualPA,
    catalog,
    csv,
    deque,
    new_workspace,
    sys,
    uart,
)

from relay_bank import Timing


def trial(i):
    rng = Random(48310 + i)
    name = catalog()[i]["name"]
    with TemporaryDirectory() as td:
        p = Path(td) / "db"
        new_workspace(p, i)
        r = Unified(p, True)
        r.frequency(7100)
        r.advance(160)
        r.pa = a = VirtualPA(name, 0, 0.5, 25, supervised=True)
        a.bridge = True
        r.advance(70)
        timing = Timing(rng.randint(3, 12), rng.randint(2, 10), rng.randint(0, 3))
        r.enable_transfer(timing)
        uart(r, 13)
        r.advance(380)
        assert r.mode == "OPERATE", name
        movements = tx = 0
        old = 0

        def advance(ms, permit_fault=False):
            nonlocal movements, tx, old
            for j in range(ms * 2):
                r.step()
                cmd, sense = r.get(182), r.get(183)
                if cmd != old:
                    assert (old, cmd) in ((0, 1), (1, 3), (3, 1), (1, 0)), (
                        name,
                        old,
                        cmd,
                    )
                    assert not r.get(992) and not r.get(151) and not r.get(96), (
                        name,
                        cmd,
                        r.time,
                    )
                    old = cmd
                    movements += 1
                if r.get(992) or r.mode == "TX":
                    assert cmd == sense == 3 and not r.get(180) and not r.get(96), (
                        name,
                        r.time,
                        r.mode,
                        sense,
                    )
                if a.output["bias_request"] or a.output["bias"]:
                    assert cmd == sense == 3 and not r.get(180) and not r.get(96), (
                        name,
                        r.time,
                        a.output,
                    )
                    tx += 1
                if not permit_fault:
                    assert r.mode != "FAULT", (name, r.time, r.m.report())

        def key(on):
            r.p.port[5] = 0 if on else 4096

        r.frequency(14060)
        advance(9)
        key(True)
        advance(155)
        assert r.mode == "HOLD" and not movements, (name, r.mode, movements)
        key(False)
        advance(130)
        key(True)
        advance(55)
        assert r.mode == "TX" and tx, (name, r.mode)
        a.drive = 5
        advance(20)
        assert a.output["watts"] > 0, (name, a.output)
        key(False)
        a.drive = 0
        advance(70)
        assert old == 0 and not r.get(183)
        # Keep OPERATE active for a second stream of overlapping PTT edges
        # and short SPI gaps, below the peer timeout.
        races = Random(19700 + i)
        for cycle in range(24):
            key(True)
            advance(races.randint(1, 45))
            peer = r.p.partner
            r.p.partner = SimpleNamespace(spi=deque())
            advance(races.randint(1, 2))
            r.p.partner = peer
            key(False)
            advance(races.randint(1, 45))
        advance(90)
        assert old == 0 and not r.get(183) and r.mode == "OPERATE", (name, r.mode, old)
        counts = [0] * 5
        # One hundred seeded perturbations followed by a terminal peer loss.
        for k in range(100):
            action = rng.randrange(5)
            counts[action] += 1
            if action == 0:
                key(True)
            elif action == 1:
                key(False)
            elif action == 2:
                r.frequency(rng.choice([7100, 7160, 14060, 21100]))
            elif action == 3:
                # Single idle protection pulses. A keyed trip is tested separately.
                key(False)
                advance(8)
                r.forced = rng.choice((1, 2))
                r.apply_pins()
                advance(3)
                r.forced = 0
                r.apply_pins()
            else:
                # Button mailbox. A selection may persist in the disposable workspace.
                r.put(111, rng.choice([4, 12, 11]))
            advance(rng.randint(1, 28))
        key(False)
        advance(150)
        r.p.partner = SimpleNamespace(spi=deque())
        advance(35, True)
        assert r.mode == "FAULT" and not r.get(992), (name, r.mode)
        return [
            name,
            timing.operate,
            timing.release,
            timing.bounce,
            *counts,
            movements,
            tx,
            r.mode,
            r.snapshot[1],
        ]


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build operate_ms release_ms bounce_ms key unkey frequency idle_trip button transfer_edges bias_ticks after_peer_loss virtual_revision".split()
        )
        for row in pool.map(trial, range(37)):
            w.writerow(row)
            f.flush()
