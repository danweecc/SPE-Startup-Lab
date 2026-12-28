"""Generate a self-contained hardware research index using published evidence only."""

import json

from wiring import H, read


def inventory():
    models = {r["build"]: r["model"] for r in read("board-builds")}
    data = {n: [] for n in models}
    paths = {(r["build"], r["cpu"], r["pin"]): r["edges"] for r in read("pin-sites")}
    for r in read("wiring"):
        n, bus, pad, net, ev, obs = map(
            r.get,
            ["build", "bus", "pad", "net_2011_2K", "evidence", "build_observation"],
        )
        grade = {
            "package": "Confirmed",
            "2K reference": "Reference",
            "firmware only": "Partial",
            "inferred filter": "Inferred",
            "unknown": "Unknown",
        }[ev]
        detail = ev
        if bus == "CPU1" and pad in ("RA14", "RA15"):
            detail = "Core timer polls active-low protection • four reads per build"
        if bus == "CPU2" and pad == "RA14":
            detail = "2K reference • pull-up, likely high alarm, no stock PORT read" if n.endswith("pk1") else "Unverified wiring • no stock PORT read"
        if bus == "CPU2" and pad == "RD12" and not n.endswith("pk1"):
            grade = "Partial"
            detail = "IC5 serviced • source unresolved"
        if (
            bus == "CPU1"
            and pad == "RD9"
            and n in ("14_10_15_A_15s.pk2", "31_07_18_C_15s.pk2")
        ):
            detail = "Keyed low → amplifier alarm • source unresolved"
            grade = "Partial"
        if bus == "CPU1" and pad == "RD9" and n.endswith("pk1"):
            detail = "FAN5 on drawing • IC2 disabled in test"
        data[n].append(
            [
                "Expander" if " " in bus else "Pin",
                bus,
                r["pin"],
                pad,
                net,
                grade,
                detail,
                obs,
                paths.get((n, bus, pad), ""),
            ]
        )
    coverage = read("io-coverage")
    hits = {
        (r["build"], r["cpu"], r["type"], r["resource"]): r["observed"]
        for r in coverage
    }
    banks = sorted({r["resource"] for r in coverage if r["type"] == "bank"})
    for n in data:
        for cpu, bus in [("M", "CPU1"), ("P", "CPU2")]:
            for cat, kind, items in [
                ("adc", "ADC", [f"AN{i}" for i in range(16)]),
                ("bank", "Peripheral", banks),
            ]:
                for item in items:
                    raw = hits.get((n, cpu, cat, item), "")
                    grade = "Partial" if raw in ("stock", "both") else "Unknown"
                    note = "Register activity only"
                    if cat == "adc":
                        note = "No stock sample in survey"
                        if raw in ("stock", "both"):
                            note = "Sampled by stock firmware"
                            if cpu == "M" and item in (
                                "AN0",
                                "AN1",
                                "AN2",
                                "AN3",
                                "AN4",
                                "AN5",
                                "AN8",
                            ):
                                note = {
                                    "AN0": "PA forward / digital peak",
                                    "AN1": "PA reverse",
                                    "AN2": "Antenna forward • profile dependent",
                                    "AN3": "Antenna reverse",
                                    "AN4": "Input envelope",
                                    "AN5": "Temperature",
                                    "AN8": "Gain display"
                                    if n.endswith("pk1")
                                    else "Converted • consumer unresolved",
                                }[item]
                                grade = (
                                    "Partial" if "unresolved" in note else "Confirmed"
                                )
                            if cpu == "P" and item == "AN5" and n.endswith("pk1"):
                                grade = "Confirmed"
                                note = "SPI 04 • auxiliary voltage display"
                            if cpu == "P" and item in ("AN1", "AN2"):
                                grade = "Confirmed"
                                note = "PA voltage" if item == "AN1" else "PA current"
                    elif cpu == "P" and item in ("IC1", "IC2", "IC3", "IC4"):
                        grade = "Confirmed"
                        note = "SPI 07 bit " + str(int(item[-1]) - 1)
                    elif cpu == "P" and item == "IC5" and not n.endswith("pk1"):
                        note = (
                            "Duty → SPI 04"
                            if n in ("14_10_15_A_15s.pk2", "31_07_18_C_15s.pk2")
                            else "ISR serviced • no SPI 04 observed"
                        )
                    data[n].append(
                        [
                            kind,
                            bus,
                            "",
                            item,
                            "",
                            grade,
                            note if raw else "",
                            raw or "not observed",
                            "",
                        ]
                    )
    return models, data


def render():
    models, data = inventory()
    shared = {}
    ids = {
        n: [shared.setdefault(tuple(r), len(shared)) for r in rows]
        for n, rows in data.items()
    }
    payload = json.dumps(
        [models, ids, list(shared)], ensure_ascii=False, separators=(",", ":")
    ).replace("<", "\\u003c")
    page = (
        (H / "coverage.template")
        .read_text(encoding="utf-8-sig")
        .replace("/*DATA*/", payload)
    )
    (H / "coverage.html").write_text(page, encoding="utf8", newline="\n")


if __name__ == "__main__":
    render()
