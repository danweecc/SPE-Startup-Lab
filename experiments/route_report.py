"""Reduce private route_probe traces to reproducible firmware-free measurements."""

import csv
import json
import struct
import sys
from pathlib import Path

from board_profiles import auxiliary
from core_matrix import jobs
from fw import dis


def static(a):
    z = dis(a)

    def reg(k):
        return z.get(k, "")

    rg = next(
        (
            k
            for k, v in z.items()
            if "0x61a0(" in v
            and v.startswith("sw ")
            and reg(k - 4).endswith(", 0x2000")
        ),
        0,
    )
    limits = [
        int(reg(k).split()[-1], 0)
        for k in range(rg - 64, rg, 4)
        if reg(k).startswith("sltiu ")
    ]
    ra = [
        k
        for k, v in z.items()
        if v.startswith("sw ")
        and "0x6020(" in v
        and any(reg(j).endswith(", -0x41") for j in range(k - 20, k, 4))
    ]

    def offsets(ks):
        return " ".join(f"{k:X}" for k in ks)

    t = a.find(struct.pack("<10H", *(1 << j for j in range(9, -1, -1))))
    sites = []
    if t >= 0:
        words = struct.unpack_from("<12H", a, t)
        assert words[10:] == (0x8080, 0)
        w = next(k - 16 for k, v in z.items() if v == "ori $v0, $a3, 0x40")
        for k, v in z.items():
            if v != f"jal {0xD000000 + w:#x}":
                continue
            arg = next(
                reg(j)
                for j in [k + 4, *range(k - 4, k - 88, -4)]
                if reg(j).startswith(("addiu $a0, $zero", "move $a0, $zero"))
            )
            if arg.endswith(", 2"):
                sites.append(k)
        assert len(sites) in (6, 8, 12)
        assert all(not (v & 0x7C00) for v in words)
        if len(sites) == 12:
            assert any(
                reg(k) == "addiu $a0, $zero, 0x14" for k in range(sites[3], sites[4], 4)
            )
            assert all(not ((v + w) & 0x7C00) for v in words for w in words if v != w)
    return {
        "table22": offsets([t]) if t >= 0 else "",
        "runtime22": offsets(sites[:-4]),
        "init22": offsets(sites[-4:]),
        "RG13_set": offsets([rg]) if rg else "",
        "compare": " ".join(map(str, limits)),
        "RA6_masked_sites": offsets(ra),
    }


def read(root):
    records = {}
    for f in root.glob("*.jsonl"):
        if f.stem not in ("routes", "aux", "ports", "second", "hotkey", "ramp"):
            continue
        for x in map(json.loads, f.read_text().splitlines()):
            records[x["name"], x["mode"]] = x["results"]
    return records


def save(name, rows):
    with (Path(__file__).parent.parent / "hardware" / name).open(
        "w", encoding="utf8", newline=""
    ) as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main(lib, root):
    records = read(root)
    timings = []
    activity = []
    pins = []
    aux = []
    temperatures = []
    for _, name, a, _ in jobs(lib):

        def phases(mode, build=name):
            return records[build, mode]

        small = not name.endswith(".pk1")
        for mode in ("fine", "connected", "open"):
            for phase in ("7140", "back"):
                y = phases(mode)[phase]
                edges = y["edges"]
                vals = []
                for e in edges:
                    if not vals or vals[-1][1] != e[1]:
                        vals.append(e)
                assert vals[0][1] != vals[-1][1], (name, phase)
                first = vals[1]
                last = vals[-1]
                bus = [(t, w) for t, p, d, w in y["bus"] if not p and d == 34]
                if small:
                    assert bus and bus[-1][1] == last[1]
                    kind = {0: "gap", 160: "overlap"}.get(bus[0][1], "direct")
                    duration = round(bus[-1][0] - bus[0][0], 3)
                else:
                    kind = "decoder"
                    duration = ""
                fields = [
                    "ms",
                    "filter",
                    "K_OUT",
                    "RA7",
                    "RF1",
                    "RD6",
                    "ALC",
                    "P0",
                    "P1",
                    "RA6",
                    "RG13",
                    "RG14",
                    "peer_RF0",
                    "peer_RG01",
                    "AUX",
                    "exciter_W",
                ]
                timings.append(
                    dict(
                        build=name,
                        mode=mode,
                        phase=phase,
                        kind=kind,
                        first_ms=bus[0][0] if small else first[0],
                        final_ms=last[0],
                        duration_ms=duration,
                        **dict(zip(fields[2:], first[2:])),
                        P0_writes=" ".join(
                            f"{t}/{v & 255}"
                            for t, pc, v in y["spi"]
                            if v & 0xF100 == 0x1100
                        ),
                    )
                )
                if mode == "fine":
                    activity.extend(
                        dict(build=name, phase=phase, **dict(zip(fields, e)))
                        for e in edges
                    )
        for mode in ("panel", "aux2", "ports"):
            for step, v in phases(mode).items():
                word = v["edges"][-1][14]
                info = auxiliary(word)
                tags = v.get("tags", []) if mode == "ports" else []
                if mode == "ports" and tags:
                    assert info["route"] in tags
                aux.append(
                    dict(
                        build=name,
                        mode=mode,
                        step=step,
                        word=f"{word:04X}",
                        changed22=" ".join(
                            f"{t}/{w:04X}"
                            for t, peer, d, w in v["bus"]
                            if not peer and d == 34
                        ),
                        **info,
                        tag23_routes=" ".join(map(str, tags)),
                        lcd=v["lcd"].strip(),
                        RA6=v["edges"][-1][9],
                    )
                )
        pins.append(dict(build=name, **static(a)))
        for mode in ("heat", "hotkey", "sensors", "ramp"):
            for step, v in phases(mode).items():
                temperatures.append(
                    {
                        "build": name,
                        "mode": mode,
                        "step": step,
                        "RG13": v["edges"][-1][10],
                        "RA6": v["edges"][-1][9],
                        "OC1": v["oc"][0],
                        "OC2": v["oc"][1],
                        "lcd": v["lcd"].strip(),
                    }
                )
    assert len(pins) == 37
    for file, data in [
        ("route-times", timings),
        ("route-edges", activity),
        ("route-sites", pins),
        ("aux-outputs", aux),
        ("thermal-outputs", temperatures),
    ]:
        save(file + ".csv", data)
        print(file, len(data))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
