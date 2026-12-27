"""Resolve a complete target before writing the replacement CPU1's private copy."""

MODES = ("OFF", "REMOTE", "SO2R", "COMBINER")
TWO = {4, 5, 10, 24, 26, 27}
FIXED = {9, 11, 24, 26, 27}
ALSO = {0, 1, 2, 6, 7, 8, 15, 16, 17, 18, 19, 22, 23, 25, 28, 34, 35, 36}
RESET = ALSO | {3, 21, 30}
SCALARS = {
    "port_index": (0x80DB, 7),
    "light": (0x7FFF, 15),
    "contrast": (0x8000, 15),
    "fan": (0x80DC, 2),
}


def addresses(i, g):
    return (
        0x42 + 2 * g,
        0x3E + 2 * g,
        (0xB1 if i == 5 else 0xAE) if i in TWO else 0xB2 + g,
        2 if not g else 0x46,
        0x80DA if i in TWO or i == 11 else 0x80E2 + g,
        0x80E6 + g,
    )


def scopes(i):
    return ("shared",) if i in TWO or i == 11 else ("A", "B")


def state(i, e):
    result = {}
    for g, key in enumerate(scopes(i)):
        a = addresses(i, g)
        enabled = [MODES[k + 1] for k in range(3) if e[a[k]] == 1 and i not in FIXED]
        mode = enabled[0] if len(enabled) == 1 else "CONFLICT" if enabled else "OFF"
        ports = 6 if i in TWO or enabled else 4
        receive = i in TWO or not enabled
        result[key] = dict(
            mode=mode,
            ports=ports,
            visible=receive,
            tun={str(k + 1): not bool(e[a[3]] & 1 << k) for k in range(ports)},
            rx={
                str(k + 1): "ONLY"
                if not e[a[4]] & 1 << k
                else "ALSO"
                if i in ALSO and not e[a[5]] & 1 << k
                else "RTX"
                for k in range(0 if i in ALSO else 1, 6 if i in TWO else 4)
            },
        )
    return result


def plan(i, e, patch, bands):
    # Fields are numeric command selectors, never host-supplied EEPROM addresses.
    ops = []
    shadow = bytearray(e)

    def put(g, k, value, mask=255):
        addr = (
            addresses(i, g)[k]
            if k < 6
            else list(SCALARS.values())[k - 6][0]
            if k < 10
            else 0
        )
        new = (shadow[addr] & ~mask) | (value & mask)
        if new != shadow[addr]:
            shadow[addr] = new
            ops.append((g, k, addr, mask, new))

    prefs = patch.get("set", {})
    for k, (key, (_, limit)) in enumerate(SCALARS.items(), 6):
        if key not in prefs:
            continue
        v = prefs[key]
        if type(v) is not int or not 0 <= v <= limit:
            raise ValueError(key)
        if key == "fan":
            if i == 11 or v not in (1, 2):
                raise ValueError("fan must be 1 or 2 on supported profiles")
            if i not in TWO:
                if "fan_bit" in prefs and prefs["fan_bit"] != (v == 2):
                    raise ValueError("fan conflict")
                prefs = dict(prefs, fan_bit=v == 2)
        put(0, k, v)
    policies = patch.get("policy", {})
    if not isinstance(policies, dict) or set(policies) - set(scopes(i)):
        raise ValueError("invalid policy scope")
    previous = state(i, e)
    if not policies and not patch.get("antennas") and not patch.get("selected"):
        return ops, [], [], prefs
    for g, key in enumerate(scopes(i)):
        p = policies.get(key, {})
        if not isinstance(p, dict) or set(p) - {"mode", "tun", "rx"}:
            raise ValueError(key)
        if not p:
            continue
        mode = p.get("mode", previous[key]["mode"])
        if mode not in MODES or (i in FIXED and mode != "OFF"):
            raise ValueError("unsupported mode")
        if "mode" in p and i not in FIXED:
            for k in range(3):
                if mode != MODES[k + 1]:
                    put(g, k, 0)
            if mode != "OFF":
                if i in RESET:
                    put(g, 4, 255)
                    if i in ALSO:
                        put(g, 5, 255)
                if i in TWO and mode == "COMBINER" and e[0] == 1:
                    put(0, 10, 0)
                put(g, MODES.index(mode) - 1, 1)
        target = state(i, shadow)[key]
        for field in ("tun", "rx"):
            values = p.get(field, {})
            if not isinstance(values, dict) or set(values) - set(target[field]):
                raise ValueError("invalid port for " + field)
            if field == "rx" and values and not target["visible"]:
                raise ValueError("RX page is hidden")
            for port, v in values.items():
                bit = 1 << (int(port) - 1)
                if field == "tun":
                    if type(v) is not bool:
                        raise ValueError("tun expects boolean")
                    put(g, 3, 0 if v else bit, bit)
                else:
                    if v not in ("RTX", "ONLY", "ALSO") or (
                        v == "ALSO" and i not in ALSO
                    ):
                        raise ValueError("unsupported receive policy")
                    put(g, 4, 0 if v == "ONLY" else bit, bit)
                    if i in ALSO:
                        put(g, 5, 0 if v == "ALSO" else bit, bit)
    current = state(i, shadow)
    changes = {}
    selections = {}
    for entry in patch.get("antennas", []):
        if not isinstance(entry, dict):
            raise ValueError("invalid antenna")
        side = (("IN1", "IN2") if i in TWO else ("A", "B")).index(entry.get("scope"))
        k = (side, entry.get("index"), entry.get("slot"))
        if k in changes:
            raise ValueError("duplicate assignment")
        changes[k] = entry
    for entry in patch.get("selected", []):
        if not isinstance(entry, dict) or set(entry) != {"scope", "index", "slot"}:
            raise ValueError("invalid selection")
        side = (("IN1", "IN2") if i in TWO else ("A", "B")).index(entry["scope"])
        index = entry["index"]
        slot = entry["slot"]
        if (
            type(index) != int
            or not 0 <= index < bands
            or type(slot) != int
            or not 1 <= slot <= (3 if i in TWO else 2)
            or (side, index) in selections
        ):
            raise ValueError("selection range")
        selections[side, index] = slot
    grid = 0x8001 if i == 24 else 0x8100
    extra = []
    sel = []
    for side in range(2):
        key = "shared" if len(scopes(i)) == 1 else scopes(i)[side]
        policy = current[key]
        p = policies.get(key, {})
        for ix in range(bands):
            base = grid + 2 * (side * bands + ix)
            count = 3 if i in TWO else 2
            old_select = 1 + ((e[base + 1] >> 4) & 3)
            active = selections.get((side, ix), old_select)
            ports = []
            eligible = []
            edited = False
            for slot in range(1, count + 1):
                addr = base + (slot - 1) // 2
                shift = 4 * ((slot - 1) % 2)
                old = (e[addr] >> shift) & 15
                entry = changes.get((side, ix, slot))
                port = entry.get("port") if entry else old & 7
                if entry:
                    if type(port) != int or not 0 <= port <= policy["ports"]:
                        raise ValueError("port unavailable in target mode")
                    edited = True
                ports.append(port)
                number = str(port)
                tun = policy["tun"].get(number, False)
                rx = policy["visible"] and policy["rx"].get(number) == "ONLY"
                if 1 <= port <= policy["ports"] and not rx:
                    eligible.append(slot)
                if entry:
                    if port != old & 7:
                        entry.setdefault("bypass", False)
                    if entry.get("bypass") and (tun or not port):
                        raise ValueError("bypass needs a non-tunable assigned port")
                    if tun:
                        entry.setdefault("bypass", False)
                elif old & 8 and tun and number in p.get("tun", {}):
                    extra.append(
                        dict(
                            scope=("IN1", "IN2")[side]
                            if i in TWO
                            else ("A", "B")[side],
                            index=ix,
                            slot=slot,
                            port=port,
                            bypass=False,
                        )
                    )
            if edited and any(ports.count(v) > 1 for v in ports if 0 < v <= 6):
                raise ValueError("duplicate antenna in band")
            if (side, ix) in selections and active not in eligible:
                raise ValueError("selected antenna unavailable")
            if (
                active not in eligible
                and (edited or p.get("rx") or "mode" in p)
                and eligible
            ):
                active = eligible[0]
            if active != old_select:
                sel.append((side, ix, active - 1, base + 1))
    return ops, extra, sel, prefs
