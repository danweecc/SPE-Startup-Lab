"""Build-specific logical choices shared by LCD and dashboard."""

from settings import RATES, FLAGS, SIM, choices, layout, policy, resolve, summary
from targets import encode

ISSUES = {
    1: "Conflicting switch modes",
    2: "RX ONLY and ALSO overlap",
    4: "COMBINER needs input 1",
    8: "Tunable port marked bypass",
    16: "Invalid or duplicate antenna",
    32: "Unavailable selected slot",
    64: "Invalid bank, fan or display/PORT control",
    128: "Invalid CAT configuration",
}


def inspect(m, snap):
    i = snap[0]
    faults = resolve(m, encode(i, {}, layout(i) >> 8 & 255, FLAGS), True)
    return [v for k, v in ISSUES.items() if k & faults]


def fields(snap):
    r = summary(*snap)
    i = r["build"]
    result = []

    def add(name, values, current, labels=None):
        result.append(
            dict(
                name=name,
                labels=list(labels or map(str, values)),
                index=values.index(current) if current in values else 255,
            )
        )

    for k, v in r["flags"].items():
        if k != "fan_bit":
            add(k.upper(), [False, True], v, ["Off", "On"])
    if r["bank"] is not None:
        add("BANK", [0, 1], r["bank"], ["A", "B"])
    for k, v in r["controls"].items():
        add(
            k.upper(),
            list(range(1 if k == "fan" else 0, policy.SCALARS[k][1] + 1)),
            v,
            list(map(str, RATES)) if k == "port_index" else None,
        )
    for side in ("cat1", "cat2"):
        old = r[side]
        rows = choices(i)
        labels = [
            " ".join(
                x[k] for k in ("radio", "model", "option") if x[k] and x[k] != "ALL"
            )
            for x in rows
        ]
        current = next(
            (
                x
                for x in rows
                if all(
                    (x[k] or None) == old.get(k) for k in ("radio", "model", "option")
                )
            ),
            None,
        )

        add(side.upper() + " RADIO", rows, current, labels)
        if current and current["baud_index_offset"]:
            add(side.upper() + " BAUD", RATES, old["baud"])
        if current and int(current["civ_max"]):
            values = ["DISABLED", *range(1, 1 + int(current["civ_max"]))]
            labels = ["DISABLED"] + [f"{x:02X}h" for x in values[1:]]
            add(
                side.upper() + " CI-V",
                values,
                values[labels.index(old["civ"])] if old["civ"] in labels else None,
                labels,
            )
    for scope, p in r["policy"].items():
        if i not in policy.FIXED:
            add(scope + " MODE", policy.MODES, p["mode"])
        for key in ("tun", "rx"):
            if key == "rx" and not p["visible"]:
                continue
            for port, v in p[key].items():
                opts = (
                    [False, True]
                    if key == "tun"
                    else ["RTX", "ONLY"] + (["ALSO"] if i in policy.ALSO else [])
                )
                add(f"{scope} {key.upper()} ANT{port}", opts, v)
    for row in r["assignments"]:
        scope = row["scope"].upper().replace("BANK ", "").replace("INPUT ", "IN")
        name = f"{scope} ROW {row['index']}"
        pol = r["policy"].get(scope, r["policy"].get("shared"))
        slots = 3 if i in policy.TWO else 2
        for k in range(slots):
            old = row["slots"][k] if row["slots"] else None
            opts = [(0, False)] + [
                (n, b)
                for n in range(1, pol["ports"] + 1)
                for b in ([False] if pol["tun"][str(n)] else [False, True])
            ]
            add(
                f"{name} SLOT {k + 1}",
                opts,
                (old["port"], old["flag"]) if old else None,
                [
                    "ANT" + str(n) + (" BYPASS" if b else "") if n else "NONE"
                    for n, b in opts
                ],
            )
        add(name + " ACTIVE", list(range(1, slots + 1)), row["selected"])
    return result


def install(m, items):
    # Optional parity check. Never supply the guest with menu data.
    for _ in range(12):
        if m.c.get(SIM + 220):
            break
        m.step(18000)
    if m.c.get(SIM + 220) != len(items):
        raise ValueError("CPU1 menu length mismatch")
