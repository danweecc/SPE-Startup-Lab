"""Replay ADC conversion and state-zero decisions against paired startup snapshots."""

import csv, sys, struct, hashlib
from pathlib import Path
from detector_fixtures import all_jobs
from antenna_detector import family, ratio, gains, stimulus
from matrix import CPU, dis
from unicorn.mips_const import UC_MIPS_REG_A0, UC_MIPS_REG_0, UC_MIPS_REG_SP
from rf_layout import layout
from calibration import profiles


def audit(job, root, *, trace_gate=False):
    i, n, a, b = job
    d = dis(a)
    g = next(k for k, s in d.items() if s.endswith(", 0x15e"))
    g = (
        g - 4
        if d[g].startswith("slti")
        else next(
            k
            for k in range(g, g + 660, 4)
            if d[k].startswith("lhu")
            and d[k + 4].startswith("sltu")
            and "$a1" in d[k + 4]
        )
    )
    ram = d[g].split(", ")[1]
    stores = [k for k, s in d.items() if s.startswith("sh ") and s.endswith(ram)]
    t = stores[1]
    start = max(
        j for j in range(t - 2000, t, 4) if d[j].startswith("addiu $sp, $sp, -")
    )

    key = hashlib.sha256(a).hexdigest()
    cfg = layout(key)
    cal = profiles()[key]["t"]
    gp = 65536 + int(d[0x102C].split()[-1], 0)
    off = gp + int(ram.split("(")[0], 0)
    targets = {int(s[4:], 0) & 0x3FFFF for s in d.values() if s.startswith("jal ")}
    h = max(p for p in targets if start - 12 <= p <= start)
    entry = max(p for p in targets if g - 600 < p < g)
    stop = stores[-1] + 8
    reset = next(k for k in range(t, t + 256, 4) if d[k].startswith("sb "))

    def addr(k):
        return gp + int(d[k].split(", ")[1].split("(")[0], 0)

    c = CPU(a, d)
    for p in sorted(root.glob(f"{i}-*.ram")):
        identity = int(p.stem.split("-")[1])
        data = p.read_bytes()
        boot = p.with_suffix(".boot").read_bytes()
        raw = data.index(struct.pack("<4H", 43, 155, 22, 111))
        selector = boot[cal["selector"]] if cal["selector"] is not None else None

        def sample(op, f, r, an0=111):
            c.u.mem_write(0, data)
            c.put(cfg["op"], op, 1)
            c.put(raw, r, 2)
            c.put(raw + 2, f, 2)
            c.put(raw + 6, an0, 2)
            c.put(raw + 8, an0, 2)
            c.put(addr(reset), 1, 1)
            for j, val in enumerate([84, 111, an0, 22, f, r]):
                c.put(addr(reset + 4 + 4 * j), val)
            c.u.reg_write(UC_MIPS_REG_SP, 0xA0007000)
            c.u.reg_write(UC_MIPS_REG_A0, op)
            c.run(h, stop)
            return c.get(off) & 65535

        def accepted(v, override=None):
            c.u.mem_write(0, boot)
            c.put(cfg["state"], 0, 1)
            c.put(cfg["enable"], 1, 1)
            c.put(off, v, 2)
            c.u.reg_write(UC_MIPS_REG_SP, 0xA0007000)
            if override is not None:
                c.put(addr(entry), override, 1)
            c.run(entry, g + 8)
            reg = (
                int.from_bytes(a[g + 4 : g + 8], "little")
                >> (16 if d[g + 4].startswith("sltiu") else 11)
            ) & 31
            return c.u.reg_read(UC_MIPS_REG_0 + reg)

        thresholds = [accepted(v) for v in (349, 350, 499, 500)]
        extra = {}
        if trace_gate and not d[g + 4].startswith("sltiu"):
            assert d[entry].startswith("lbu") and "($gp)" in d[entry]
            enabled = [v for v in range(256) if accepted(350, v)]
            assert bool(thresholds[1]) == (boot[addr(entry)] in enabled)
            extra = dict(gate_ram=hex(addr(entry)), gate_byte=boot[addr(entry)],
                         gate_500="/".join(map(str, enabled)))
        assert thresholds in ([1, 0, 0, 0], [1, 1, 1, 0]), thresholds
        limit = 350 if not thresholds[1] else 500
        p1 = [
            (x["ee"], boot[x["ram"]])
            for x in cal["rows"]
            if x["field"].startswith("P1 ")
        ]
        model = family(key)
        series = (
            boot[cfg["op"] + 12]
            if model == "april25"
            else boot[0x3CC]
            if model == "taurus"
            else 0
        )
        tagged = int.from_bytes(data[off : off + 2], "little")
        assert off == cfg["antenna_swr"]
        assert tagged == sample(0, 155, 43), (i, tagged)
        for op in (0, 1):
            for f, r, pd in [
                (155, 43, 111),
                (155, 43, 217),
                (200, 100, 200),
                (100, 50, 100),
                (10, 0, 10),
                (200, 200, 200),
                (25, 32, 12),
                (21, 8, 31),
                (300, 159, 330),
                (1023, 555, 600),
                (20, 0, 20),
            ]:
                observed = sample(op, f, r, pd)
                expected = ratio(model, series, op, f, r, pd)
                assert observed == expected, (
                    i,
                    identity,
                    op,
                    f,
                    r,
                    pd,
                    observed,
                    expected,
                )
            values = []
            for swr in (1, 2, 3, 4, 6):
                f, r = stimulus(model, series, op, 158, (swr - 1) / (swr + 1), 158)
                values.append(sample(op, f, r, 158))
            fg, rg, alt = gains(model, series, op)
            floor = (2100 + fg - 1) // fg
            assert (
                sample(op, floor - 1, 0, floor - 1) == 0
                and sample(op, floor, 0, floor) == 100
            )
            if trace_gate:
                # Fixed AN2 and AN0. Locate the first raw AN3 code refused.
                lo, hi = 0, 1024
                while lo < hi:
                    mid = (lo + hi) // 2
                    if sample(op, 155, mid, 155) < limit:
                        lo = mid + 1
                    else:
                        hi = mid
                assert 0 < lo < 1024
                before, after = (sample(op, 155, r, 155) for r in (lo-1, lo))
                assert accepted(before) and not accepted(after)
                extra.update(reject_an3=lo, below=before, above=after)
                for field in ("gate_ram", "gate_byte", "gate_500"):
                    extra.setdefault(field, "")
            yield dict(
                **extra,
                minimum_counts=floor,
                series=series,
                id=i,
                file=n,
                identity=identity,
                operate=op,
                model=model,
                conversion=hex(h),
                antenna=hex(off),
                entry=hex(entry),
                compare=hex(g),
                limit=limit,
                forward="AN0" if alt else "AN2",
                forward_pct=fg,
                reverse_pct=rg,
                tagged_tune=tagged,
                selector=selector,
                P1="/".join(str(v) for _, v in p1),
                **dict(zip(["swr1", "swr2", "swr3", "swr4", "swr6"], values)),
            )


if __name__ == "__main__":
    jobs = all_jobs()
    rows = [row for job in jobs for row in audit(job, Path(sys.argv[6]))]
    assert {row["id"] for row in rows} == {j[0] for j in jobs}
    with open(sys.argv[7], "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(len(rows))
