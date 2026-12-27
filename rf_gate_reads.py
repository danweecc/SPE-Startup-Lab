"""Trace direct GP-relative CPU1 load sites up to each first commanded change."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from unicorn import UC_HOOK_CODE

from detector_audit import audit
from lab import BASE
from rf_gate import HEADER, dis, jobs, run

FIELDS = "Vraw Iraw V I PA_dW PA_SWR ANT_SWR peak_dW pep8 max4 avg4 avg3 avg2 avg1 max0 avg0 temp".split()


class Probe:
    def setup(self, job, r):
        d = dis(job[2])
        from rf_gate import curves, fields

        gp = 65536 + int(d[0x102C].split()[-1], 0)
        f = fields(d)
        addresses = [gp + f[k] for k in "viVI"] + [
            int(curves()[job[1]]["pa_result"], 16),
            r.m.rf["antenna_swr"] + 2,
            r.m.rf["antenna_swr"],
        ]
        self.done = True
        adc = int(audit(job)[2], 16)
        calls = [
            k
            for k, v in d.items()
            if v.startswith("jal ") and int(v.split()[1], 0) & 0x3FFFF == adc
        ]
        stores = sorted(
            gp + int(v.split(", ")[1].split("(")[0], 0)
            for k, v in d.items()
            if calls[6] < k < calls[6] + 288
            and v.startswith("sh ")
            and v.endswith("($gp)")
        )
        assert len(stores) == 9 and stores == list(
            range(stores[0], stores[0] + 18, 2)
        ), job[1]
        self.r = r
        self.addr = dict(
            zip(
                addresses + [int(curves()[job[1]]["standby_result"], 16)] + stores,
                FIELDS,
                strict=True,
            )
        )
        assert len(self.addr) == len(FIELDS)
        self.out = []

        def read(u, pc, size, data):
            if self.done:
                return
            self.hits[data].append(((r.elapsed - self.start) // 36, pc - BASE))

        for k, v in d.items():
            if v.startswith(("lh ", "lhu ", "lw ", "lb ", "lbu ")) and v.endswith(
                "($gp)"
            ):
                loc = gp + int(v.split(", ")[1].split("(")[0], 0)
                for a in [loc, loc + 2] if v.startswith("lw ") else [loc & ~1]:
                    if a in self.addr:
                        r.m.u.hook_add(
                            UC_HOOK_CODE, read, a, begin=BASE + k, end=BASE + k
                        )

    def begin(self, freq, start):
        self.freq = freq
        self.start = start
        self.done = False
        self.hits = {a: [] for a in self.addr}

    def event(self, row):
        if self.done:
            return
        s = dict(zip(HEADER, row, strict=True))
        if not (("L" if self.freq == 7160 else "filter") in s["event"].split("+")):
            return
        self.done = True
        for a, name in self.addr.items():
            val = int.from_bytes(self.r.m.u.mem_read(a, 2), "little")
            hits = self.hits[a]
            self.out.append(
                [
                    row[0],
                    self.freq,
                    s["us"],
                    name,
                    hex(a),
                    val,
                    len(hits),
                    sum(s["us"] - 5100 <= t < s["us"] - 100 for t, _ in hits),
                    hits[-1][0] if hits else "",
                    " ".join(sorted({hex(pc) for _, pc in hits})),
                ]
            )


def check(job):
    p = Probe()
    run(job, probe=p)
    return p.out


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build target command_us field addr value reads prior_5ms last_slice_us sites".split()
        )
        for rows in pool.map(check, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()
