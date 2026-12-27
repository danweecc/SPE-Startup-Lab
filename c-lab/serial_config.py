"""LAB3 configuration client. Only virtual UART bytes cross the bridge."""

import json, socket, struct
from binascii import crc_hqx
import settings
import state_backup as b
from settings_lab import receive
from tune_tables import tables

SPANS = tables()[0]


def crc(data):
    return struct.pack("<H", crc_hqx(data, 65535))


def request(op, key, offset=0, data=b""):
    body = bytes([op, 1]) + key + struct.pack("<H", offset) + data
    return b"\x55\x55\x55\xb0" + bytes([len(body) + 2]) + body + crc(body)


class Local:
    def __init__(self, r):
        self.r = r

    def __call__(self, data):
        r = self.r
        tx = r.m.tx[1]
        start = len(tx)
        r.send(data)
        for _ in range(40000):
            r.step()
            if len(tx) >= start + 4 and len(tx) >= start + 4 + tx[start + 3]:
                return bytes(tx[start:])
        raise TimeoutError(
            (
                "CPU1 reply timeout",
                r.mode,
                r.m.report(),
                r.get(137),
                bytes(tx[start : start + 22]),
            )
        )


class Socket:
    def __init__(self, port=17332):
        self.s = socket.create_connection(("127.0.0.1", port), timeout=60)
        self.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.s.sendall(b"SPELAB3\n")
        if receive(self.s, 4) != b"LAB3":
            raise ValueError("LAB3 required")

    def __call__(self, data):
        self.s.sendall(bytes([1, len(data)]) + data)
        out = bytearray()
        while len(out) < 4 or len(out) < 4 + out[3]:
            tag, n = receive(self.s, 2)
            payload = receive(self.s, n)
            if tag == 1:
                out.extend(payload)
            elif tag != 4:
                raise ValueError("bad bridge packet")
        return bytes(out)

    def close(self):
        self.s.close()


class Link:
    def __init__(self, exchange):
        self.exchange = exchange
        self.key = bytes(10)
        self.info()

    def info(self):
        self.fields = struct.unpack("<H", self.rpc(0))[0]
        self.i, self.identity, self.session, self.gen = struct.unpack("<BBII", self.key)
        self.slots = sorted({x[4] for x in SPANS[self.i]})
        if self.fields != len(b.masks(self.i)) or self.size != self.fields + 36 * len(
            self.slots
        ):
            raise ValueError("layout mismatch")

    def rpc(self, op, off=0, data=b""):
        frame = self.exchange(request(op, self.key, off, data))
        body = frame[4:-2]
        if (
            len(frame) < 22
            or frame[:3] != b"SC\x01"
            or frame[3] != len(frame) - 4
            or crc(body) != frame[-2:]
            or body[0] != op
            or int.from_bytes(body[12:14], "little") != off
        ):
            raise ValueError("bad CPU1 response")
        if body[1]:
            raise ValueError(
                "CPU1 "
                + ["", "CRC", "stale", "denied", "order", "record", "commit"][body[1]]
            )
        if op and (body[2:8] != self.key[:6] or op != 4 and body[2:12] != self.key):
            raise ValueError("session changed")
        self.key = body[2:12]
        self.size = int.from_bytes(body[14:16], "little")
        return body[16:]

    def control(self, kind, value):
        selector = ("frequency", "input", "antenna", "power").index(kind) + 1
        if type(value) != int or not 0 <= value <= 60000:
            raise ValueError("invalid operating value")
        self.rpc(6, 0, struct.pack("<BI", selector, value))

    def read(self):
        raw = b"".join(self.rpc(1, j) for j in range(0, self.size, 60))
        if len(raw) != self.size:
            raise ValueError("short read")
        return raw

    def snapshot(self, raw):
        # Sparse scratch image for the existing JSON codec, never persisted.
        e = bytearray([255]) * 262144
        e[179 if self.i in b.policy.TWO else 156] = self.identity
        for (a, m), v in zip(b.masks(self.i), raw[: self.fields], strict=True):
            e[a] = v
        for j, a in enumerate(b.routes(self.slots)):
            k = self.fields + 3 * j
            e[a : a + 3] = raw[k : k + 3]
        return self.i, self.gen, bytes(e)

    def pack(self, e):
        return bytes(e[a] & m for a, m in b.masks(self.i)) + b"".join(
            e[a : a + 3] for a in b.routes(self.slots)
        )

    def upload(self, raw, prior=None):
        if len(raw) != self.size:
            raise ValueError("bad upload size")
        start, stop = 0, self.size
        if prior is not None and prior[: self.fields] == raw[: self.fields]:
            diff = [
                j
                for j in range(self.fields, self.size, 3)
                if prior[j : j + 3] != raw[j : j + 3]
            ]
            if not diff:
                return
            start, stop = diff[0], diff[-1] + 3
            self.rpc(2, start, struct.pack("<H", stop - start))
        else:
            self.rpc(2)
        for j in range(start, stop, 60):
            self.rpc(3, j, raw[j : min(j + 60, stop)])
        self.rpc(4, stop, crc(raw[start:stop]))
        self.info()
        if self.read() != raw:
            raise ValueError("serial readback failed")

    def export(self):
        return b.export(self.snapshot(self.read()), SPANS)

    def preview(self, blob, selection=None):
        raw = self.read()
        snap = self.snapshot(raw)
        self.baseline = raw
        info, target = b.plan(snap, SPANS, blob)
        out = self.pack(target)
        if selection:
            out = select(self, raw, out, selection)
            info, _ = b.plan(snap, SPANS, b.export(self.snapshot(out), SPANS))
        before = b.document(snap, SPANS)
        after = b.document(self.snapshot(out), SPANS)
        differences = []

        def diff(path, x, y):
            if x == y or len(differences) >= 20:
                return
            if isinstance(x, dict) and isinstance(y, dict):
                for k in sorted(set(x) | set(y)):
                    diff(path + "." + k, x.get(k), y.get(k))
            elif isinstance(x, list) and isinstance(y, list):
                for j, (a, c) in enumerate(zip(x, y)):
                    if a != c:
                        diff(path + "[" + str(j) + "]", a, c)
            else:
                differences.append([path, x, y])

        for name in info["changed"]:
            if name != "packed":
                diff(name, before[name], after[name])
        info["differences"] = differences
        info["confirmation"] = b.digest([self.key.hex(), raw.hex(), out.hex()])
        return info, out


def select(link, current, target, q):
    if q == {"atu": True}:
        return current[: link.fields] + target[link.fields :]
    if set(q) - {"scope", "antenna", "slot", "band", "settings"}:
        raise ValueError("unknown selection")
    if q == {"settings": True}:
        return target[: link.fields] + current[link.fields :]
    if "settings" in q:
        raise ValueError("invalid selection")
    result = bytearray(current)
    found = False
    for j in range(12 * len(link.slots)):
        route, idx = divmod(j, len(link.slots))
        slot = link.slots[idx]
        if (
            q.get("scope", route // 6) != route // 6
            or q.get("antenna", 1 + route % 6) != 1 + route % 6
            or q.get("slot", slot) != slot
        ):
            continue
        if "band" in q:
            bands = {
                160: (1700, 2200),
                80: (3300, 4300),
                60: (4900, 5600),
                40: (6700, 7500),
                30: (9900, 10400),
                20: (13700, 14700),
                17: (17700, 18500),
                15: (20600, 21800),
                12: (24500, 25400),
                10: (27000, 31000),
                6: (48000, 56000),
                4: (67000, 73000),
            }
            lo, hi = bands[q["band"]]
            if not any(x[4] == slot and lo <= x[0] <= hi for x in SPANS[link.i]):
                continue
        k = link.fields + j * 3
        result[k : k + 3] = target[k : k + 3]
        found = True
    if not found:
        raise ValueError("no matching ATU routes")
    return bytes(result)


def execute(link, q):
    action = q["verb"]
    if action == "export":
        return json.loads(link.export())
    if action not in ("preview", "restore"):
        raise ValueError("unknown transfer")
    if "memory" in q:
        s = json.loads(link.export())
        s.pop("checksum")
        item = q["memory"]
        g, a, k = (item[name] for name in ("scope", "antenna", "slot"))
        if any(type(x) != int for x in (g, a, k)) or g not in (0, 1) or not 1 <= a <= 6:
            raise ValueError("bad route")
        s["atu"][(g * 6 + a - 1) * len(link.slots) + link.slots.index(k)] = item[
            "record"
        ]
        blob = b.encode(dict(s, checksum=b.digest(s)))
    elif "patch" in q:
        raw = link.read()
        snap = link.snapshot(raw)
        target, _ = settings.edit_image(link.i, snap[2], q["patch"])
        blob = b.export((link.i, link.gen, target), SPANS)
    else:
        blob = b.encode(q["document"])
    info, out = link.preview(blob, q.get("selection"))
    if action == "restore":
        if q.get("confirmation") != info["confirmation"]:
            raise ValueError("stale preview")
        link.upload(out, link.baseline)
        info.update(verified=True, new_generation=link.gen)
    return info


def web(r, server, q):
    # Exclusive local UART turn. Drain already queued dashboard traffic,
    # retain its bytes, then remove only the private configuration exchanges.
    if not r.enabled or not r.get(133) & 2 or server.mode != "clock":
        raise ValueError("Connect SPE-dash in LAB3 mode first")
    if not r.idle() or (
        r.mode != "STANDBY"
        and not (
            q["verb"] == "control"
            and q["kind"] == "frequency"
            and r.mode == "HOLD"
            and not r.get(60)
        )
    ):
        raise ValueError("Return to idle standby")
    if q["verb"] == "restore" and not server.write:
        raise ValueError("Read-only lab")
    r.put(133, r.get(133) | 4)
    r.advance(60)
    tx = r.m.tx[1]
    start = len(tx)
    try:
        link = Link(Local(r))
        if q["verb"] == "control":
            if not server.write:
                raise ValueError("Read-only lab")
            link.control(q["kind"], q["value"])
            r.advance(140)
            return r.info()
        result = execute(link, q)
        if q["verb"] == "export":
            rows = [
                {
                    key: row[key]
                    for key in (
                        "radio",
                        "model",
                        "option",
                        "baud_index_offset",
                        "civ_max",
                    )
                }
                for row in settings.choices(link.i)
            ]
            labels = {
                str(s): next(x[0] for x in SPANS[link.i] if x[4] == s)
                for s in link.slots
            }
            return dict(
                snapshot=result,
                choices=rows,
                frequencies=labels,
                ranges=[[row[0], row[1], row[4]] for row in SPANS[link.i]],
                fixed=link.i in b.policy.FIXED,
            )
        return result
    finally:
        del tx[start:]
        r.put(133, r.get(133) & ~4)


def main():
    import argparse
    from pathlib import Path

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("verb", choices=["export", "preview", "restore"])
    p.add_argument("file", type=Path)
    p.add_argument("--port", type=int, default=17332)
    p.add_argument("--confirmation")
    p.add_argument("--selection", type=json.loads)
    args = p.parse_args()
    q = dict(verb=args.verb, selection=args.selection, confirmation=args.confirmation)
    if args.verb != "export":
        q["document"] = json.loads(args.file.read_bytes())
    transport = Socket(args.port)
    try:
        result = execute(Link(transport), q)
    finally:
        transport.close()
    if args.verb == "export":
        with args.file.open("xb") as f:
            f.write(b.encode(result))
        print(result["file"], len(result["atu"]), "ATU positions")
    else:
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
