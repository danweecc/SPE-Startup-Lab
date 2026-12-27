"""Idle-only draft editor for replacement LCD. No writes until explicit Save."""

from state_backup import address, decode
from settings import summary


def close(r):
    r.draft = None
    r.put(169, 0)
    r.view_key = None
    r.put(156, 0)


def show(r):
    d = r.draft
    j = d["sel"]
    name, labels = d["items"][j]
    ix = d["values"][j]
    label = labels[ix] if ix < len(labels) else "UNSET"

    def line(x, width):
        return str(x).upper().encode("ascii", "replace")[:width].ljust(width)

    msg = line(name, 32) + line(label, 52)
    for j, k in enumerate(range(256, 277)):
        r.put(k, int.from_bytes(msg[4 * j : 4 * j + 4], "little"))
    r.put(169, 1)


def begin(r, setup, spans):
    page = r.get(156)
    i, n, data, _ = r.snapshot
    index = r.get(159)
    d = dict(sel=0, generation=n, items=[], values=[], page=page, index=index)

    def add(name, labels, ix):
        d["items"].append((name, labels))
        d["values"].append(ix)

    if setup or page == 1:
        d["type"] = "config"
        scopes = summary(*r.snapshot)["assignments"]
        a = scopes[index % len(scopes)]
        prefix = (
            a["scope"].upper().replace("BANK ", "").replace("INPUT ", "IN")
            + f" ROW {a['index']} "
        )
        d["ids"] = []
        for j, x in enumerate(r.fields):
            if (" ROW " not in x["name"]) if setup else x["name"].startswith(prefix):
                d["ids"].append(j)
                add(x["name"], x["labels"], x["index"])
    elif page == 2:
        d["type"] = "atu"
        scope = index % 2
        ant = 1 + index // 2 % 6
        lo, hi, _, _, slot = spans[i][index // 12 % len(spans[i])]
        addr = d["addr"] = address(scope, ant, slot)
        value = decode(data[addr : addr + 3])
        for k, (key, limit) in enumerate([("L", 128), ("C", 1024), ("SIDE", 2)]):
            add(
                f"{scope + 1} ANT{ant} {lo}-{hi} {key}",
                range(limit),
                value[k] if value else 0,
            )
        add("ATU RECORD", ["EMPTY", "STORE"], int(value is not None))
    elif page == 3:
        d["type"] = "power"
        r.inspect_tick()
        side, row = r.get(160), r.get(161)
        d["base"] = 36 * (side - 1) + row * 3
        d["prefs"] = r.prefs.copy()
        for k, label in enumerate(
            ["LOW", "FULL"] if i == 25 else ["LOW", "MID", "MAX"]
        ):
            key = str(d["base"] + k)
            add(
                f"CAT{side} ROW {row} {label}",
                ["INHERIT"] + list(range(51 if i == 9 else 101)),
                1 + r.prefs["levels"].get(key, -1),
            )
    else:
        raise ValueError("Open an editable record first")
    if not d["items"]:
        raise ValueError("No fields")
    d["original"] = d["values"][:]
    r.draft = d
    show(r)


def action(r, server, q, spans, request):
    if (
        not r.write
        or not server.write
        or r.mode != "STANDBY"
        or not r.idle()
        or not r.p.port[5] & 4096
        or r.get(116)
        or r.get(137)
        or r.get(156) == 0
    ):
        raise ValueError("Writable idle LCD browser required")
    if r.snapshot[1] != q.get("generation"):
        raise ValueError("Reload stale workspace")
    op = q["op"]
    if op in ("edit", "setup"):
        if r.get(169):
            raise ValueError("Finish the open edit")
        begin(r, op == "setup", spans)
        return True
    d = r.draft
    if (
        not d
        or not r.get(169)
        or (r.get(156), r.get(159), r.snapshot[1])
        != (d["page"], d["index"], d["generation"])
    ):
        raise ValueError("No current draft")
    j = d["sel"]
    v = d["values"]
    if op == "save":
        if v == d["original"]:
            raise ValueError("No changes")
        if d["type"] == "power":
            if d["prefs"] != r.prefs:
                raise ValueError("Stale power settings")
            levels = r.prefs["levels"].copy()
            for k, x in enumerate(v):
                key = str(d["base"] + k)
                if x:
                    levels[key] = x - 1
                else:
                    levels.pop(key, None)
            r.save_preferences(dict(r.prefs, levels=levels))
        elif d["type"] == "atu":
            if not v[3] and not d["original"][3]:
                raise ValueError("Choose STORE to create a memory")
            a = d["addr"]
            data = bytearray(r.snapshot[2])
            data[a : a + 3] = (
                bytes([v[0], v[1] & 255, (v[1] >> 8) | (v[2] << 6)])
                if v[3]
                else b"\xff" * 3
            )
            r.persist(bytes(data))
        else:
            edits = {str(k): x for k, x, y in zip(d["ids"], v, d["original"]) if x != y}
            r.put(169, 0)
            try:
                request(
                    r,
                    server,
                    dict(action="apply", generation=d["generation"], changes=edits),
                )
            finally:
                if r.draft:
                    r.put(169, 1)
        close(r)
    elif op == "discard":
        close(r)
    elif op in ("next", "prev"):
        d["sel"] = (j + (1 if op == "next" else -1)) % len(v)
        show(r)
    elif op in ("inc", "dec", "plus10", "minus10"):
        count = len(d["items"][j][1])
        v[j] = (v[j] + dict(inc=1, dec=-1, plus10=10, minus10=-10)[op]) % count
        show(r)
    else:
        raise ValueError("Invalid LCD action")
    return True
