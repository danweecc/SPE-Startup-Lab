"""Encode requested fields only. No EEPROM addresses or derived decisions."""

import policy
from settings_store import integer


def encode(i, patch, bands, flags):
    q = bytearray([255]) * 130
    q[0] = q[1] = 0
    prefs = patch.get("set", {})
    for key, bit in flags.items():
        if key in prefs:
            if type(prefs[key]) is not bool:
                raise ValueError(key)
            q[0] |= bit
            if prefs[key]:
                q[1] |= bit
    if "bank" in prefs:
        q[2] = ("A", "B").index(prefs["bank"])
    for j, key in enumerate(policy.SCALARS, 3):
        if key in prefs:
            q[j] = integer(prefs[key], 0, 254)
    scopes = policy.scopes(i)
    groups = patch.get("policy", {})
    if not isinstance(groups, dict):
        raise ValueError("policy")
    for key, p in groups.items():
        off = 8 + 13 * scopes.index(key)
        if not isinstance(p, dict) or set(p) - {"mode", "tun", "rx"}:
            raise ValueError("bad policy")
        if "mode" in p:
            q[off] = policy.MODES.index(p["mode"])
        for field, base in (("tun", 0), ("rx", 6)):
            values = p.get(field, {})
            if not isinstance(values, dict):
                raise ValueError(field)
            for port, v in values.items():
                if port not in ("1", "2", "3", "4", "5", "6"):
                    raise ValueError("port")
                if field == "tun" and type(v) is not bool:
                    raise ValueError(field)
                q[off + base + int(port)] = (
                    int(v) if field == "tun" else ("RTX", "ONLY", "ALSO").index(v)
                )
    for field in ("antennas", "selected"):
        for item in patch.get(field, []):
            if not isinstance(item, dict):
                raise ValueError(field)
            side = (("A", "B") if bands == 12 else ("IN1", "IN2")).index(
                item.get("scope")
            )
            n = side * bands + integer(item.get("index"), 0, bands - 1)
            slot = integer(item.get("slot"), 1, 2 if bands == 12 else 3) - 1
            k = 34 + 4 * n + (slot if field == "antennas" else 3)
            if q[k] != 255:
                raise ValueError("duplicate request")
            if field == "selected":
                q[k] = slot
            else:
                if "bypass" in item and type(item["bypass"]) is not bool:
                    raise ValueError("bypass")
                q[k] = integer(item.get("port"), 0, 6) | (
                    16 if "bypass" not in item else 8 * item["bypass"]
                )
    return bytes(q)
