"""Read CPU2 CAT and timeout fields on builds matching the 1200 tick clear."""

import switch_study as study
from unicorn.mips_const import UC_MIPS_REG_GP
import sys, csv
from pathlib import Path

make = study.rig


def offset(data):
    return int.from_bytes(data[:2], "little", signed=True)


def run(task):
    j, case = task
    i, name, m, p = j
    k = p.find(bytes.fromhex("b004852404004014"))
    result = dict(id=i, build=name, trial=case, clear_pc="", stores="", spi="")
    if k < 8 or k % 4 or p[k + 14 : k + 16] != bytes.fromhex("80af"):
        return result
    result["clear_pc"] = hex(k + 12)
    fields = [offset(p[k + 12 :]), offset(p[k - 8 :]), offset(p[k + 16 :])]
    log = []

    def watch(job):
        r = make(job)
        step = r.step
        last = None
        zero = 2200 + sum(dt for name, v, dt in study.events[:9])

        def sample():
            nonlocal last
            step()
            if r.time < zero - 850:
                return
            u = r.p.u
            gp = u.reg_read(UC_MIPS_REG_GP)
            now = tuple(
                int.from_bytes(u.mem_read((gp + d) & 65535, size), "little")
                for d, size in zip(fields, [4, 4, 1])
            )
            if last is None or now[::2] != last[::2]:
                log.append((r.time - zero, *now))
                last = now

        r.step = sample
        return r

    study.rig = watch
    try:
        row = study.release(j, case)
    finally:
        study.rig = make
    result["stores"] = str(log)
    result["spi"] = (
        row[5]
        if isinstance(row, list)
        else next((t for t, k, v in row["spi"] if k == 5 and v == 7100), None)
    )
    return result


if __name__ == "__main__":
    jobs = list(study.jobs(Path(sys.argv[1])))
    with study.ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = None
        for row in pool.map(
            run, [(j, "repeat") for j in jobs] + [(jobs[7], t) for t in (41, 42)]
        ):
            if not w:
                w = csv.DictWriter(f, row)
                w.writeheader()
            w.writerow(row)
            f.flush()
