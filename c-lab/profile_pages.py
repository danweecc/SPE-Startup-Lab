"""Sample translated instruction load and IRQ dispatch during a LAB3 page transfer."""

from pathlib import Path
from tempfile import TemporaryDirectory
import json
from unified import Unified, new_workspace
from serial_config import Link, Local, crc, request
from serial_stress import traffic, frame
from test_irq import pulse


def case(when):
    with TemporaryDirectory() as d:
        p = Path(d) / "test"
        new_workspace(p, 7)
        r = Unified(p, True)
        r.frequency(14050)
        r.advance(150)
        r.features_on(3)
        traffic(r)
        l = Link(Local(r))
        raw = bytes([100, 219, 66]) * 32
        off = l.size - len(raw)
        l.rpc(2, off, len(raw).to_bytes(2, "little"))
        for j in range(0, len(raw), 60):
            l.rpc(3, off + j, raw[j : j + 60])
        r.send(frame(0xA3))
        r.advance(90)
        start_seq = r.get(135)
        r.send(request(4, l.key, l.size, crc(raw)))
        a, b = r.m.dispatch, r.p.dispatch
        for m in (a, b):
            m.profile()
            m.stats.clear()
        seen = {}
        entered = []
        execute = r.m.execute

        def measure(budget):
            if a.stack and a.stack[-1] in (15, 19):
                entered.append([a.stack[-1], a.clock - seen["edge"]])
            return execute(budget)

        r.m.execute = measure

        def both():
            seen["edge"] = a.clock
            pulse(r, 3)

        for k in range(3000):
            if k % 20 == 0:
                for ch in (0, 1):
                    b.incoming[ch].extend(b"FA00014050000;")
            if when and not seen and r.pages.stats["target"]:
                seen["scheduled"] = a.clock + when
                a.after(when, both)
            r.step()
            if k >= 50 and not r.get(137):
                break
        assert k < 2999
        assert not a.watchdog and not b.watchdog
        if when:
            assert len(entered) == 2 and r.snapshot[1] == 0
        else:
            assert r.snapshot[1] == 1
        return dict(
            push=r.get(135) - start_seq,
            offset=when,
            dispatch=entered,
            steps=k + 1,
            cores=[
                dict(
                    mean=round(m.clock / (k + 1)),
                    peak=m.stats["max_instructions"],
                    over=m.stats["over_budget"],
                    skid=m.stats["max_skid"],
                )
                for m in (a, b)
            ],
        )


if __name__ == "__main__":
    for delta in (0, 10, 100, 500, 1000, 2000):
        print(json.dumps(case(delta)), flush=True)
