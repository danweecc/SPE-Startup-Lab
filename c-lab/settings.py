"""Persistent private virtual EEPROM for the replacement CPU1. Offline only."""

import argparse
import json
import os
from pathlib import Path

from run import SIM, Core, build, readback

# isort: split
import policy

from eeprom_report import RATES, cat, decode, table
from flash import catalog
from settings_store import SIZE, create, integer, update

FLAGS = {"beep": 2, "start_bit": 4, "temperature_bit": 8, "fan_bit": 32}


def choices(i):
    return table("cat-choices.csv", i)


def layout(i):
    rows = choices(i)
    cap = max(int(x["civ_max"]) for x in rows)
    bands = 10 if i == 24 else 11 if catalog()[i]["name"].endswith(".pk1") else 12
    return cap | bands << 8 | int(any(x["bit7"] for x in rows)) << 16


def command(m, op, side=0, value=0, rate=0, model=0, civ=255):
    for k, v in enumerate((side, value, rate, model, civ), 43):
        m.c.put(SIM + 4 * k, v)
    m.c.put(SIM + 196, 0)
    m.c.put(SIM + 168, op)
    m.step(18000)
    if m.c.get(SIM + 196) != 1 or m.report()["fault"] or m.report()["permit"]:
        raise ValueError("replacement CPU1 rejected settings operation")


def resolve(m, target, audit=False):
    m.u.mem_write(0x4000, target.ljust(136, b"\xff"))
    m.c.put(SIM + 168, 9 if audit else 8)
    for _ in range(30):
        m.step(18000)
        if m.c.get(SIM + 196) != 3:
            break
    if m.c.get(SIM + 196) != 1 or m.report()["fault"] or m.report()["permit"]:
        raise ValueError("CPU1 rejected conflicting or unavailable SET options")
    return m.c.get(SIM + 216)


def guest(i, image, *, strict=False, retained=None, wdt_reset=False):
    if len(image) != SIZE:
        raise ValueError("expected a complete 256 KiB virtual EEPROM")
    program = readback("1watch")
    if strict:
        import struct
        if not 0 <= i < 37 or any(program[0x1F00:0x1F08]):
            raise ValueError("Missing blank CPU1 profile record or invalid profile")
        data = bytearray(program)
        struct.pack_into("<II", data, 0x1F00, 0x53504331, i)
        program = bytes(data)
    m = Core(program, 0, 0, retained=retained, wdt_reset=wdt_reset)
    if strict:
        m.panel_contacts = ()
    m.ee[:] = image
    m.adc[2:5] = [0, 0, 0]
    m.adc[6] = 480
    if not strict:
        m.c.put(SIM + 200, i)
    return m


def serial_words(m, i):
    before = len(m.changes)
    for side in (0, 1):
        x = cat(i, m.ee, side + 1)
        if x["warnings"] or not x.get("baud") or x["radio"] == "SPE":
            raise ValueError(f"Input {side + 1} needs a supported serial radio")
        command(m, 5, side)
    if len(m.changes) != before:
        raise RuntimeError("unexpected write while loading CAT")
    return tuple(m.c.get(SIM + 4 * k) for k in (39, 40))


def edit_image(i, original, patch):
    """Stage a transaction on a disposable CPU. Check each bus write and final bytes."""
    if not isinstance(patch, dict) or set(patch) - {
        "cat1",
        "cat2",
        "set",
        "antennas",
        "policy",
        "selected",
    }:
        raise ValueError("expected cat1, cat2, set, policy, selected or antennas")
    from copy import deepcopy

    patch = deepcopy(patch)
    for k, t in (("set", dict), ("antennas", list), ("selected", list)):
        if k in patch and not isinstance(patch[k], t):
            raise ValueError(k)
    m = guest(i, original)
    expected = bytearray(original)
    allowed = {}
    bands = layout(i) >> 8 & 255

    def expect(addr, value, mask=255):
        allowed[addr] = allowed.get(addr, 0) | mask
        expected[addr] = (expected[addr] & ~mask) | (value & mask)

    from targets import encode

    target = bytearray(encode(i, patch, bands, FLAGS)) + bytearray([255] * 6)
    for side, key in enumerate(("cat1", "cat2")):
        if key not in patch:
            continue
        req = patch[key]
        if not isinstance(req, dict) or set(req) - {
            "radio",
            "model",
            "option",
            "baud",
            "civ",
        }:
            raise ValueError(key)
        old = cat(i, original, side + 1)
        radio = req.get("radio", old.get("radio"))
        matches = [x for x in choices(i) if x["radio"] == radio]
        for field in ("model", "option"):
            if field in req:
                matches = [x for x in matches if x[field] == req[field]]
            elif len(matches) > 1 and radio == old.get("radio") and old.get(field):
                matches = [x for x in matches if x[field] == old[field]]
        if len(matches) != 1:
            raise ValueError(
                f"{key}: choose a unique radio, model and option from choices"
            )
        row = matches[0]
        base = 0x8029 + 27 * side
        code = int(row["code"])
        tag = code | int(row["bit7"] or 0) << 7
        expect(base, tag)
        model = int(row["model_code"] or 0)
        if row["model_code"]:
            expect(base + (2 if radio == "TEN-TEC" else 1), model)
        rate = civ = 255
        if row["baud_index_offset"]:
            offset = base + int(row["baud_index_offset"])
            if "baud" in req:
                rate = RATES.index(integer(req["baud"], 1200, 115200))
            else:
                rate = integer(original[offset], 0, 7)
            expect(offset, rate)
        elif "baud" in req:
            raise ValueError("no serial rate for this choice")
        cap = int(row["civ_max"])
        if cap:
            addr = 0x80E4 + side
            v = req.get("civ", "DISABLED" if original[addr] == 255 else original[addr])
            civ = 255 if v == "DISABLED" else integer(v, 1, cap)
            expect(addr, civ)
        elif "civ" in req:
            raise ValueError("no CI-V editor on this profile")
        target[130 + side * 3 : 133 + side * 3] = bytes(
            [choices(i).index(row), rate, 0 if cap and civ == 255 else civ]
        )
    if any(patch.values()):
        resolve(m, bytes(target))
    # Independent prediction only. The guest has already run the transaction.
    ops, extra, selections, prefs = policy.plan(i, original, patch, bands)
    derived = set()
    for side, k, addr, mask, value in ops:
        derived.add(addr)
        expect(addr, value, mask)
    if not isinstance(prefs, dict) or set(prefs) - set(FLAGS) - {"bank"} - set(
        policy.SCALARS
    ):
        raise ValueError("unknown SET field")
    if "fan_bit" in prefs and i == 11:
        raise ValueError("no fan menu")
    mask = bits = 0
    for k, bit in FLAGS.items():
        if k not in prefs:
            continue
        if type(prefs[k]) is not bool or (k == "fan_bit" and bands != 12):
            raise ValueError(k)
        mask |= bit
        if prefs[k]:
            bits |= bit
    if mask:
        expect(1, bits, mask)
    if "bank" in prefs:
        if bands != 12 or prefs["bank"] not in ("A", "B"):
            raise ValueError("bank")
        bank = int(prefs["bank"] == "B")
        expect(44, bank)
    seen = set()
    if not isinstance(patch.get("antennas", []), list):
        raise ValueError("antennas must be an array")
    for entry in patch.get("antennas", []) + extra:
        if not isinstance(entry, dict) or set(entry) - {"bypass"} != {
            "scope",
            "index",
            "slot",
            "port",
        }:
            raise ValueError("expected scope, index, slot, port")
        scopes = ("A", "B") if bands == 12 else ("IN1", "IN2")
        side = scopes.index(entry["scope"])
        index = integer(entry["index"], 0, bands - 1)
        slot = integer(entry["slot"], 1, 2 if bands == 12 else 3) - 1
        port = integer(entry["port"], 0, 6)
        addr = (0x8001 if i == 24 else 0x8100) + 2 * (side * bands + index) + slot // 2
        shift = 4 * (slot % 2)
        if (addr, shift) in seen:
            raise ValueError("duplicate assignment")
        seen.add((addr, shift))
        bypass = entry.get("bypass")
        if "bypass" in entry and type(bypass) is not bool:
            raise ValueError("expected boolean bypass")
        value = port | (8 if bypass else 0)
        expect(addr, value << shift, (7 if bypass is None else 15) << shift)
    for side, ix, slot, addr in selections:
        expect(addr, slot << 4, 0x30)
    # Independent guard even if a future field descriptor is incorrect.
    # The complete upper half includes all tuning memories.
    protected = [(45, 0x8001), (0x805F, 0x80E4), (0x80E6, 0x8100), (0x8130, SIZE)]
    if not layout(i) & 255:
        protected.append((0x80E4, 0x80E6))
    if derived - {
        0,
        2,
        0x3E,
        0x40,
        0x42,
        0x44,
        0x46,
        0xAE,
        0xB1,
        0xB2,
        0xB3,
        0x7FFF,
        0x8000,
        0x80DA,
        0x80DB,
        0x80DC,
        0x80E2,
        0x80E3,
        0x80E6,
        0x80E7,
    }:
        raise RuntimeError("address outside policy region")
    for _, a, old, new in m.changes:
        addr = int(a, 16)
        if (
            (any(lo <= addr < hi for lo, hi in protected) and addr not in derived)
            or addr not in allowed
            or (old ^ new) & ~allowed[addr]
        ):
            raise RuntimeError(
                f"build {i} unexpected EEPROM bus write {a}: {old}->{new} expected {expected[addr]}"
            )
    if m.ee != expected:
        raise RuntimeError("EEPROM readback mismatch")
    return bytes(m.ee), [x[1] for x in m.changes]


def defaults(i):
    image = bytearray([255]) * SIZE
    image[1] = 0
    image[179 if i in policy.TWO else 156] = catalog()[i].get("fixture_identity", 255)
    bands = layout(i) >> 8 & 255
    grid = 0x8001 if i == 24 else 0x8100
    image[grid : grid + 4 * bands] = bytes([0x21, 0 if bands == 12 else 3]) * (
        2 * bands
    )
    patch = {k: {"radio": "ICOM", "baud": 9600} for k in ("cat1", "cat2")}
    if layout(i) >> 8 & 255 == 12:
        patch["set"] = {"bank": "A"}
    return edit_image(i, image, patch)[0]


def transaction(path, patch=None, preview=False, expected=None):
    if patch is None:
        return update(path)

    def apply(i, n, data):
        if expected is not None and expected != (i, n, data):
            raise ValueError("Workspace changed. Reopen before saving.")
        return edit_image(i, data, patch)

    return update(path, apply, preview)


def summary(i, n, data, writes):
    r = decode(i, data)
    return {
        "build": i,
        "file": r["file"],
        "generation": n,
        "sha256": r["sha256"],
        "writes": writes,
        "cat1": r["cat"][0],
        "cat2": r["cat"][1],
        "flags": {
            k: bool(data[1] & v)
            for k, v in FLAGS.items()
            if k != "fan_bit" or (i != 11 and r["bank_raw"] is not None)
        },
        "bank": r["bank_raw"],
        "assignments": r["assignments"],
        "policy": policy.state(i, data),
        "controls": {
            k: data[a] for k, (a, _) in policy.SCALARS.items() if i != 11 or k != "fan"
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in (
        "init",
        "show",
        "choices",
        "apply",
        "preview",
        "export",
        "run",
        "gui",
        "audit",
        "backup",
        "verify",
        "restore",
    ):
        p = sub.add_parser(name)
        p.add_argument("workspace", type=Path)
        if name in ("backup", "verify", "restore"):
            p.add_argument("archive", type=Path)
        if name == "restore":
            p.add_argument("--confirm", required=True)
            p.add_argument("--protected", action="store_true")
        if name == "init":
            p.add_argument("build_id", type=int)
            p.add_argument("--seed", type=Path)
        if name in ("apply", "preview"):
            p.add_argument("patch", type=Path)
        if name == "export":
            p.add_argument("output", type=Path)
            p.add_argument("--original", action="store_true")
        if name == "run":
            p.add_argument("package", type=Path)
    a = parser.parse_args()
    if a.action == "audit":
        from front_panel import inspect

        build(watch=True, quiet=True)
        snap = transaction(a.workspace)
        issues = inspect(guest(snap[0], snap[2]), snap)
        print(
            json.dumps(dict(build=snap[0], generation=snap[1], issues=issues), indent=2)
        )
        return
    if a.action in ("backup", "verify", "restore"):
        from recovery import pack, restore, verify

        snap = transaction(a.workspace)
        if a.action == "backup":
            with a.archive.open("xb") as out:
                out.write(pack(snap))
        blob = a.archive.read_bytes()
        if a.action == "restore":
            snap = restore(a.workspace, blob, a.confirm, a.protected)
        print(json.dumps(verify(snap, blob), indent=2))
        return
    if a.action in ("init", "apply", "preview", "run", "gui"):
        build(watch=True, quiet=True)
    if a.action == "gui":
        from settings_gui import editor

        editor(a.workspace)
        return
    if a.action == "init":
        integer(a.build_id, 0, len(catalog()) - 1)
        create(
            a.workspace,
            a.build_id,
            a.seed.read_bytes() if a.seed else defaults(a.build_id),
        )
    patch = None
    if a.action in ("apply", "preview"):
        patch = json.loads(a.patch.read_text(encoding="utf-8-sig"))
        if not isinstance(patch, dict):
            raise ValueError("expected settings object")
    if a.action == "export":
        data = update(a.workspace, original=a.original)[2]
        with a.output.open("xb") as f:
            f.write(data)
        return
    i, n, data, writes = transaction(a.workspace, patch, a.action == "preview")
    if a.action == "run":
        os.environ["SPE_FAST"] = "native"
        from watch_pair import trial

        from core_matrix import jobs

        (job,) = jobs(a.package)
        if i != job[0]:
            raise ValueError("wrong package for workspace")
        result = trial(job, data)
    elif a.action == "choices":
        result = choices(i)
    else:
        result = summary(i, n, data, writes)
        result["preview"] = a.action == "preview"
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
