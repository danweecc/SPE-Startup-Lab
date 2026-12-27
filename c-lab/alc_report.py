"""Summarize the three original CPU evidence runs and check the serial LCD copy."""

from alc_trace import jobs, Path, sys, csv
from fw import dis


def lcd(image):
    d = dis(image)
    candidates = [
        pc
        for pc, x in d.items()
        if x.startswith("sltiu ")
        and x.endswith(", 0x168")
        and d.get(pc + 4) == "sb $t8, 9($t7)"
    ]
    assert len(candidates) == 1, candidates
    pc = candidates[0]
    assert d[pc - 36].startswith("addiu $t1, $v0, ") and d[pc - 24] == "lbu $t8, ($a0)"
    assert d[pc - 28] == "addu $a0, $a2, $t1" and d[pc - 16] == "addu $t7, $a2, $t0"
    assert (
        d[pc - 108].startswith("addiu $t0, $a2, ")
        and d[pc - 80] == "lui $v0, 0xa000"
        and d[pc - 116] == "lui $a2, 0xa000"
    )
    return dict(
        lcd_loop=hex(pc),
        lcd_ram=hex(0xA0000000 + int(d[pc - 36].split(", ")[-1], 0)),
        packet_ram=hex(0xA0000000 + int(d[pc - 108].split(", ")[-1], 0)),
    )


def report(root, path):
    data = {}
    for source in ("stock", "detector", "pins"):
        with (path / (source + ".csv")).open() as f:
            for row in csv.DictReader(f):
                data[int(row["id"]), row["case"], int(row["khz"])] = row
    with (path / "matrix.csv").open("w", newline="") as f:
        for i, name, image, _ in jobs(root):
            out = dict(id=i, build=name, **lcd(image))
            for freq, prefix in [(7140, "band"), (7160, "slot")]:
                control = data[i, "control", freq]
                for case in ("pins", "high", "step", "feedback", "open", "return"):
                    r = data[i, case, freq]
                    assert all(
                        r[k] == control[k]
                        for k in (
                            "build",
                            "first",
                            "last",
                            "rg",
                            "codes",
                            "times",
                            "pc",
                            "warning",
                        )
                    ), (name, case)
                pin = data[i, "pins", freq]
                first, last, t = (
                    float(control["first"]),
                    float(control["last"]),
                    float(control["times"].split()[0]),
                )
                assert control["build"] == name
                for k in (
                    "first",
                    "last",
                    "p0_start",
                    "p0_end",
                    "pc",
                    "times",
                    "codes",
                ):
                    out[prefix + "_" + k] = control[k]
                out[prefix + "_timing"] = (
                    "before" if t < first else "after" if t > last else "within"
                )
                out[prefix + "_rg"] = pin["levels"]
                out[prefix + "_stores"] = pin["stores"]
                out[prefix + "_an4"] = data[i, "high", freq]["an4"]
                out[prefix + "_return_min"] = r["min_drive"]
                out[prefix + "_return_max"] = r["max_drive"]
            if not i:
                writer = csv.DictWriter(f, fieldnames=list(out))
                writer.writeheader()
            writer.writerow(out)


if __name__ == "__main__":
    report(Path(sys.argv[1]), Path(sys.argv[2]))
