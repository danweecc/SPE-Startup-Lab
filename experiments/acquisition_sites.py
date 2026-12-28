"""Find direct ADC calls near the measured trigger sites and remote startup branches."""

import csv
import sys
from pathlib import Path

from core_matrix import jobs
from fw import dis
from wiring import H, read


def inspect(job):
    name = job[1]
    fields = [name]
    for side, buf in zip("MP", job[2:4]):
        z = dis(buf)
        request = int(
            next(
                x["request_PC"]
                for x in read("adc-survey")
                if x["build"] == name and x["side"] == side
            ),
            16,
        )
        calls = [k for k, v in z.items() if v == f"jal {0xD000000 + request - 64:#x}"]
        if not calls:
            raise ValueError(name)
        block = [(k, z[k]) for k in range(calls[0], calls[0] + 420, 4) if k in z]
        div = [
            k
            for k, v in block
            if v.startswith("addiu ") and v.endswith(", $zero, 0x60")
        ]
        shifts = [k for k, v in block if v.startswith("srl ") and v.endswith(", 7")]
        fields.extend(
            [
                hex(request),
                " ".join(f"{k:X}" for k in calls),
                hex(div[0]) if div else "",
                len(shifts),
            ]
        )
        if side == "M":
            delays = [
                hex(k)
                for k, v in z.items()
                if v == "addiu $a0, $zero, 0x1770"
                and z.get(k - 4, "").startswith("jal ")
            ]
            fields.append(" ".join(delays))
    return fields


if __name__ == "__main__":
    with (H / "acquisition-sites.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build M_trigger M_calls M_96 M_shift7 M_6000 P_trigger P_calls P_96 P_shift7".split()
        )
        for j in jobs(Path(sys.argv[1])):
            w.writerow(inspect(j))
