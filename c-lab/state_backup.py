"""Scoped JSON backup for Unified. Addresses are always derived locally."""

import argparse, base64, hashlib, json
from pathlib import Path
import settings, policy

from settings_lab import Client, transaction
from flash import catalog


def encode(x):
    return json.dumps(
        x, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(x):
    return hashlib.sha256(encode(x)).hexdigest()


def masks(i):
    two = i in policy.TWO
    m = {1: 14 if two or i == 11 else 46}
    if two:
        m[0] = 255
    else:
        m[44] = 255
    for key, (a, _) in policy.SCALARS.items():
        if key != "fan" or i != 11:
            m[a] = 255
    for g in range(len(policy.scopes(i))):
        a = policy.addresses(i, g)
        if i not in policy.FIXED:
            for j in a[:3]:
                m[j] = 255
        m[a[3]] = 63
        m[a[4]] = 62 if two else 15 if i in policy.ALSO else 14
        if i in policy.ALSO:
            m[a[5]] = 15
    bands = 10 if i == 24 else 11 if two else 12
    base = 0x8001 if i == 24 else 0x8100
    for a in range(base, base + 4 * bands, 2):
        m[a] = 255
        m[a + 1] = 63 if two else 48
    rows = settings.choices(i)
    for side, base in enumerate((0x8029, 0x8044)):
        m[base] = 255
        for row in rows:
            if row["model_code"]:
                m[base + (2 if row["radio"] == "TEN-TEC" else 1)] = 255
            if row["baud_index_offset"]:
                m[base + int(row["baud_index_offset"])] = 255
            if int(row["civ_max"]):
                m[0x80E4 + side] = 255
    return sorted(m.items())


def address(scope, ant, slot):
    return (
        65536
        + 32768 * scope
        + (
            ant * 1024 + slot * 3
            if slot < 256
            else 8192 + ant * 2048 + 3 * (slot - 256)
        )
    )


def routes(slots):
    for scope in range(2):
        for ant in range(1, 7):
            for slot in slots:
                yield address(scope, ant, slot)


def decode(raw):
    if raw == b"\xff" * 3:
        return None
    l, c, h = raw
    if l > 127 or h & 188:
        raise ValueError("unrecognized virtual ATU record")
    return [l, c + 256 * (h & 3), h >> 6]


def document(snap, spans):
    i, n, e = snap[:3]
    s = settings.summary(i, n, e, [])
    s["sha256"] = catalog()[i]["sha256"]
    for k in ("cat1", "cat2"):
        s[k].pop("raw", None)
    for row in s["assignments"]:
        row.pop("word", None)
    slots = sorted({r[4] for r in spans[i]})
    s.update(
        schema="lab-settings-1",
        identity=e[179 if i in policy.TWO else 156],
        scopes=["IN1", "IN2"] if i in policy.TWO else ["A", "B"],
        slots=slots,
        packed=bytes(e[a] & mask for a, mask in masks(i)).hex(),
        atu=[decode(e[a : a + 3]) for a in routes(slots)],
    )
    return s


def export(snap, spans):
    s = document(snap, spans)
    return encode(dict(s, checksum=digest(s)))


def plan(snap, spans, blob):
    i, n, e = snap[:3]
    s = json.loads(blob)
    if not isinstance(s, dict) or s.pop("checksum", None) != digest(s):
        raise ValueError("bad settings checksum")
    src = s.get("generation")
    if (
        type(src) != int
        or src < 0
        or s.get("build") != i
        or s.get("sha256") != catalog()[i]["sha256"]
    ):
        raise ValueError("build mismatch")
    current = document(snap, spans)
    if s.get("identity") != current["identity"] or s.get("slots") != current["slots"]:
        raise ValueError("hardware or slot mismatch")
    buf = bytearray(e)
    if not isinstance(s.get("packed"), str) or not isinstance(s.get("atu"), list):
        raise ValueError("bad snapshot")
    for (a, mask), v in zip(masks(i), bytes.fromhex(s["packed"]), strict=True):
        if v & ~mask:
            raise ValueError("reserved bits")
        buf[a] = (e[a] & ~mask) | v
    count = cleared = 0
    for a, row in zip(routes(current["slots"]), s["atu"], strict=True):
        raw = b"\xff" * 3
        if row is not None:
            if (
                not isinstance(row, list)
                or len(row) != 3
                or not all(
                    type(x) == int and 0 <= x <= limit
                    for x, limit in zip(row, (127, 1023, 1))
                )
            ):
                raise ValueError("bad ATU setting")
            l, c, h = row
            raw = bytes((l, c & 255, (c >> 8) | (h << 6)))
        if raw != e[a : a + 3]:
            count += 1
            cleared += row is None
            buf[a : a + 3] = raw
    target = bytes(buf)
    if encode(document((i, src, target), spans)) != encode(s):
        raise ValueError("inconsistent settings")
    return dict(
        generation=n,
        source=src,
        changed=[
            k
            for k in (
                "cat1",
                "cat2",
                "flags",
                "bank",
                "controls",
                "policy",
                "assignments",
                "packed",
            )
            if s[k] != current[k]
        ],
        atu_changed=count,
        atu_cleared=cleared,
        confirmation=digest([n, hashlib.sha256(e).hexdigest(), digest(s)]),
    ), target


def request(server, r, q, spans):
    snap = r.snapshot
    if transaction(r.path)[:3] != snap[:3] or r.m.changes or bytes(r.m.ee) != snap[2]:
        raise ValueError("stale or pending settings")
    if q["action"] == "config_export":
        server.download = export(snap, spans)
        return len(server.download)
    info, target = plan(snap, spans, bytes(server.upload))
    if q["action"] == "config_preview":
        return info
    if not (
        server.write
        and r.write
        and r.mode == "STANDBY"
        and r.idle()
        and r.p.port[5] & 4096
        and not r.m.report()["fault"]
        and q.get("confirmation") == info["confirmation"]
    ):
        raise ValueError("write access, idle standby and current confirmation required")
    if target != snap[2]:
        r.persist(target)
    if transaction(r.path)[2] != target or bytes(r.m.ee) != target:
        raise RuntimeError("configuration readback failed")
    server.upload.clear()
    return dict(info, verified=True, new_generation=r.snapshot[1])


def transfer(c, action, path, confirmation=None):
    if action == "export":
        n = c.call("config_export")
        data = b"".join(
            base64.b64decode(c.call("read", offset=o), validate=True)
            for o in range(0, n, 8192)
        )
        if len(data) != n:
            raise ValueError("short snapshot")
        with path.open("xb") as f:
            f.write(data)
        return dict(bytes=n, records=len(json.loads(data)["atu"]))
    data = path.read_bytes()
    c.call("begin")
    for o in range(0, len(data), 8192):
        c.call("append", offset=o, data=base64.b64encode(data[o : o + 8192]).decode())
    return c.call("config_" + action, confirmation=confirmation)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["export", "preview", "restore"])
    p.add_argument("path", type=Path)
    p.add_argument("--port", type=int, default=17332)
    p.add_argument("--confirmation")
    args = p.parse_args()
    with Client(args.port) as c:
        print(
            json.dumps(transfer(c, args.action, args.path, args.confirmation), indent=2)
        )
