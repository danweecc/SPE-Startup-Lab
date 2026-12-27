"""Two independent level tables and AN4 in paired original applications."""

from check_stock import Path, ProcessPoolExecutor, sys, csv, jobs
from rx28 import configured
from unicorn import UC_HOOK_CODE
from unicorn.mips_const import UC_MIPS_REG_PC
from collections import Counter
from fw import dis


def trial(args):
    job, row = args
    i, name, b, c = job
    assert name == row["build"]
    d = dis(b)
    r = configured(job, True, True)
    m = r.m
    r.p.port[6] = r.p.port.get(6, 0) | 32768
    m.ee[0x8200:0x8248] = bytes(range(1, 37)) + bytes(range(51, 87))
    m.ee[0x8200] = 101
    m.ee[0x8224] = 100
    counts = Counter()

    def hook(u, pc, size, label):
        counts[label] += 1

    for label in ["mean_reads", "max_reads"]:
        for offset in row[label].split():
            pc = 0x9D000000 + int(offset, 16)
            m.u.hook_add(UC_HOOK_CODE, hook, label, begin=pc, end=pc)
    m.u.ctl_flush_tb()
    r.advance(2100)

    def words():
        return sorted({hex(t[2]) for t in r.trace if t[2] >> 26 == 50})

    start = words()
    r.press(11)
    r.advance(r.time + 650)
    r.press(1)
    r.advance(r.time + 650)
    r.press(11)
    r.advance(r.time + 650)
    selected = words()
    r.setptt(1)
    samples = []
    m.adc[:6] = [111, 22, 155, 43, 0, 75]
    r.advance(r.time + 1200)
    for drive in (0, 84, 160):
        m.adc[:6] = [111, 22, 155, 43, drive, 75]
        r.advance(r.time + 900)

        def get(key):
            return (
                int.from_bytes(m.u.mem_read(int(row[key], 16), 2), "little")
                if row[key]
                else None
            )

        samples.append(
            (
                get("an4_max"),
                get("an4_mean"),
                get("drive_cell"),
                tuple(m.pots),
                m.screen()[2].strip(" ~"),
            )
        )
    r.setptt(0)
    r.advance(r.time + 500)
    m.changes.clear()
    r.press(10)
    r.advance(r.time + 2200)
    from service import spans

    touched = spans(
        int(x[1], 16) for x in m.changes if 0x8200 <= int(x[1], 16) < 0x8300
    )
    return [
        i,
        name,
        " ".join(
            hex(k)
            for k, s in d.items()
            if s.startswith("ori ") and s.endswith((", 0x8200", ", 0x8224", ", 0x8221"))
        ),
        " ".join(start),
        " ".join(selected),
        touched,
        counts["mean_reads"],
        counts["max_reads"],
        *[str(x) for x in samples],
    ]


if __name__ == "__main__":
    rows = list(csv.DictReader(open(sys.argv[2])))
    with ProcessPoolExecutor(5) as pool, open(sys.argv[3], "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(
            "id build table_refs initial_C8 selected_C8 OFF_writes mean_hits peak_hits drive0 drive84 drive160".split()
        )
        for row in pool.map(trial, [(j, rows[j[0]]) for j in jobs(Path(sys.argv[1]))]):
            wr.writerow(row)
            f.flush()
