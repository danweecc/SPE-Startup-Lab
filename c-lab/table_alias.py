"""Distinct 1..72 tags test for PC table aliasing in the paired simulator."""

from itertools import repeat
from probe_inputs import jobs, Path, sys, csv, ProcessPoolExecutor, configured, dis


def trial(job, bounded=False):
    i, name, b, c = job
    d = dis(b)
    refs = [
        k
        for k, s in d.items()
        if s.startswith("ori ") and s.endswith((", 0x8200", ", 0x8221", ", 0x8224"))
    ]
    if not refs:
        return [i, name, "", "", "", "", "", "", "no table"]
    ram = [
        next(
            int(d[t].split()[-1], 0)
            for t in range(k, k + 56, 4)
            if d[t].startswith("addiu ")
            and ", 0x1" in d[t]
            and int(d[t].split()[-1], 0) > 4096
        )
        for k in refs[:2]
    ]
    stride = ram[1] - ram[0]
    r = configured(job, True, True)
    m = r.m
    r.p.port[6] = r.p.port.get(6, 0) | 32768
    tags = bytes(1 + (k + 13) % 49 for k in range(72)) if bounded else bytes(range(1, 73))
    m.ee[0x8200:0x8248] = tags
    r.advance(2200)
    snap = bytes(m.u.mem_read(ram[0], 72))
    m.changes.clear()
    r.press(10)
    r.advance(r.time + 2200)
    diff = [hex(0x8200 + n) for n, v in enumerate(tags) if m.ee[0x8200 + n] != v]
    dest = int(d[refs[1]].split()[-1], 0)
    touched = {int(a, 16) for _, a, *_ in m.changes if 0x8200 <= int(a, 16) < 0x8248}
    return [
        i,
        name,
        hex(dest),
        hex(ram[0]),
        hex(ram[1]),
        stride,
        len(touched),
        snap[stride : stride + 6].hex(),
        " ".join(diff) or "unchanged",
    ]


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow(
            "id build input2_ee ram1 ram2 stride off_bytes first6_ram2 changed_after_off".split()
        )
        for x in pool.map(trial, jobs(Path(sys.argv[1])), repeat('--bounded' in sys.argv)):
            w.writerow(x)
            f.flush()
