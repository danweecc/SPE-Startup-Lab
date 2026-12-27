"""Capture original standby LCD rows and observed EEPROM coverage offline."""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys, csv, hashlib
from core_matrix import jobs
from rx28 import configured
from rf_layout import layout


class Monitor(bytearray):
    def __init__(self, buf):
        super().__init__(buf)
        self.seen = set()

    def __getitem__(self, k):
        if isinstance(k, int):
            self.seen.add(k)
        return super().__getitem__(k)


def probe(job):
    i, name, b, c = job
    r = configured(job, True, True)
    m = r.m
    cfg = layout(hashlib.sha256(b).hexdigest())
    m.ee = Monitor(m.ee)
    r.advance(1950)
    if any("CAT NONE" in s for s in m.screen()):
        r.advance(9000)
    assert "Standby" in "".join(m.screen()), name
    r.setptt(1)
    rows = []
    for f, rev, ant, back in [
        (x, 0, 40, 0) for x in range(36 if i in (9, 11, 20) else 11)
    ] + [
        (10, 0, 20, 0),
        (111, 22, 155, 43),
        (160, 22, 155, 43),
        (160, 22, 225, 43),
    ]:
        m.adc[:6] = [f, rev, ant, back, 84, 75]
        r.advance(r.time + (365 if ant == 40 else 620))
        lcd = [s.replace("~", " ").strip() for s in m.screen()]
        assert not m.c.get(cfg["op"]) & 255
        addresses = m.ee.seen | {int(k, 16) for _, k, _, _ in m.changes}
        rows.append(
            dict(
                id=i,
                build=name,
                AN0=f,
                AN1=rev,
                AN2=ant,
                AN3=back,
                display=" / ".join(s for s in lcd[:6] if s),
                footer=lcd[-1],
                antenna_raw=m.c.get(cfg["antenna_swr"]) & 65535,
                reads=m.eeops["r"],
                writes=m.eeops["w"],
                cpu2_ops=sum(r.p.eeops.values()),
                highest=hex(max(addresses)),
                windows="/".join(
                    str(sum(a // 32768 == j for a in addresses)) for j in range(8)
                ),
            )
        )
    return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as p, open(sys.argv[2], "w", newline="") as out:
        for rows in p.map(probe, jobs(Path(sys.argv[1]))):
            if not out.tell():
                w = csv.DictWriter(out, fieldnames=rows[0])
                w.writeheader()
            w.writerows(rows)
            out.flush()
