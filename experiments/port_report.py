"""Join offline MMIO traces with direct loads, indirect calls and interrupt stubs."""

import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from core_matrix import jobs
from fw import dis

VECTORS = {
    0: "Core timer",
    5: "IC1",
    9: "IC2",
    13: "IC3",
    17: "IC4",
    21: "IC5",
    24: "UART1",
    31: "SPI2",
    32: "UART2",
}


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def save(out, name, fields, rows):
    with (out / (name + ".csv")).open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(fields.split())
        w.writerows(rows)


def mask(z, pc, reg):
    for j in range(pc + 4, pc + 24, 4):
        s = z.get(j, "")
        if ", " + reg + ", " in s:
            if s.startswith("andi "):
                return int(s.split(", ")[-1], 0)
            if s.startswith("ext "):
                a, n = [int(x, 0) for x in s.split(", ")[-2:]]
                return ((1 << n) - 1) << a
        if s.split(" ")[0] not in ("sw", "sb", "sh", "bne", "beq") and s.split(" ")[
            -1:
        ] == [reg]:
            break
    return 0


def report(root, d, out):
    events = defaultdict(Counter)
    counts = defaultdict(Counter)
    for path in (
        d / "port-events.csv",
        d / "extra/port-events.csv",
        d / "reverse/port-events.csv",
        d / "peer/port-events.csv",
        d / "band-events.csv",
        d / "special-events.csv",
    ):
        for row in read(path):
            pc = int(row["pc"], 16)
            site = (int(row["ra"], 16) & 0xFFFFFF) - 8 if int(row["ra"], 16) else pc
            events[row["build"], row["cpu"], site, row["bank"], pc][row["phase"]] += (
                int(row["reads"])
            )
    for path in (
        d / "irq-events.csv",
        d / "extra/irq-events.csv",
        d / "reverse/irq-events.csv",
        d / "peer/irq-events.csv",
    ):
        for row in read(path):
            counts[row["build"], row["cpu"], int(row["vector"])][row["phase"]] += int(
                row["services"]
            )
    sites,irq,missed=scan(jobs(root),events,counts)
    save(
        out,
        "port-sites",
        "build cpu bank extracted_bits site load access vector_envelope reads phases",
        sites,
    )
    save(
        out,
        "vectors",
        "build cpu vector source stub entry first_eret services phases",
        irq,
    )
    print(len(irq), len(sites), missed)


def scan(images, events, counts):
    irq = []
    sites = []
    matched = set()
    for _, name, m, p in images:
        for cpu, code in [("M", m), ("P", p)]:
            if code is None:
                continue
            z = dis(code)
            isrs = {}
            for v in range(64):
                stub = 512 + 32 * v
                ins = z.get(stub, "")
                if not ins.startswith(("j ", "b ")):
                    continue
                target = int(ins.split()[1], 0) & 0x7FFFF
                end = next(
                    (
                        k
                        for k in range(target, len(code), 4)
                        if z.get(k, "").startswith("eret")
                    ),
                    None,
                )
                hits = counts[name, cpu, v]
                isrs[v] = target, end
                irq.append(
                    [
                        name,
                        cpu,
                        v,
                        VECTORS.get(v, "other"),
                        hex(stub),
                        hex(target),
                        hex(end) if end else "",
                        sum(hits.values()),
                        " ".join(hits),
                    ]
                )
            helpers = {
                k - 24: k
                for k, v in z.items()
                if v == "lw $v0, 0x10($v0)" and z.get(k + 4) == "jr $ra"
            }
            for k, v in z.items():
                status = "direct"
                if v.startswith("jal ") and int(v.split()[1], 0) & 0x7FFFF in helpers:
                    load = helpers[int(v.split()[1], 0) & 0x7FFFF]
                    arg = next(
                        (
                            z[j].split(", ")[-1]
                            for j in range(k + 4, k - 48, -4)
                            if z.get(j, "").startswith("addiu $a0, $zero, ")
                        ),
                        None,
                    )
                    bank = (
                        chr(65 + int(arg, 0)) if arg and 0 <= int(arg, 0) <= 6 else "?"
                    )
                    status = "indexed"
                    bits = mask(z, k + 4, "$v0")
                else:
                    match = re.match(
                        r"l(?:w|bu?|hu?) (\$\w+), (0x6[01][0-9a-f]{2})\((\$\w+)\)", v
                    )
                    if not match:
                        continue
                    a = int(match[2], 16) - 0x6000
                    if not (a // 64 < 7 and 16 <= a % 64 < 32):
                        continue
                    bank = chr(65 + a // 64)
                    load = k
                    base = next(
                        (
                            z[j].split(", ")[1]
                            for j in range(k - 4, k - 516, -4)
                            if z.get(j, "").startswith("lui " + match[3] + ", ")
                        ),
                        None,
                    )
                    if base != "0xbf88" and (name, cpu, k, bank, k) not in events:
                        if base in ("0xbf80", "0x9d00", "0x9d01", "0xa000"):
                            continue
                        status = "unresolved base"
                    bits = mask(z, k, match[1])
                hit = events.get((name, cpu, k, bank, load), {})
                if hit:
                    matched.add((name, cpu, k, bank, load))
                active = " ".join(
                    "R" + bank + str(bit) for bit in range(16) if bits >> bit & 1
                )
                owner = next(
                    (
                        label
                        for label, (begin, end) in isrs.items()
                        if end and begin <= k <= end
                    ),
                    "",
                )
                sites.append(
                    [
                        name,
                        cpu,
                        bank,
                        active,
                        hex(k),
                        hex(load),
                        status,
                        owner,
                        sum(hit.values()),
                        " ".join(hit),
                    ]
                )
    for key in events.keys() - matched:
        n, c, pc, b, k = key
        sites.append(
            [
                n,
                c,
                b,
                "",
                hex(pc),
                hex(k),
                "dynamic only",
                "",
                sum(events[key].values()),
                " ".join(events[key]),
            ]
        )
    return sites,irq,len(events)-len(matched)


if __name__ == "__main__":
    report(*map(Path, sys.argv[1:]))
