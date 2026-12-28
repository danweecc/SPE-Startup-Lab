"""Aggregate trace and instruction evidence without treating missing coverage as free."""

from access37 import *
from collections import defaultdict
from service import spans
from calibration import profiles
from hashlib import sha256
from state_backup import masks


def literal(d, k):
    # Only unconditional immediate definitions at the call or in its delay slot.
    # A register expression, table or branch is deliberately not guessed.
    for j in (k + 4, k - 4, k - 8, k - 12, k - 16, k - 20):
        s = d.get(j, "")
        if s.startswith(("j", "b")):
            break
        if s.startswith(("ori $a0, $zero, ", "addiu $a0, $zero, ")):
            return int(s.split()[-1], 0) & 0x3FFFF
        if s == "move $a0, $zero":
            return 0
        if " $a0," in s:
            break


def ranges(v):
    for part in v.split():
        if part == "untested":
            continue
        a = [int(t, 16) for t in part.split("-")]
        yield from range(a[0], min(65535, a[-1]) + 1)


def generate(args):
    folder = Path(args[1])
    data = defaultdict(list)
    for path in args[2:]:
        for x in map(json.loads, open(path)):
            data[x["id"]].append(x)
    previous = {r["file"]: r for r in csv.DictReader(open("../evidence/service-reset.csv"))}

    def writer(name, fields):
        f = open(folder / (name + ".csv"), "w", newline="")
        files.append(f)
        w = csv.writer(f)
        w.writerow(fields.split())
        return w

    files = []
    calls = writer("sites", "id build op offset immediate observed phases before delay")
    events = writer("access", "id scenario op return_site address hits")
    summary = writer(
        "access-summary",
        "id build direct_sites observed_sites unobserved_register_sites pointer_literals R W other_window_bytes cpu2_bytes U2_seen U3_seen",
    )
    cells = writer(
        "cells", "id build device address reads writes read_phases write_phases roles"
    )
    missing = writer(
        "unresolved", "id build op offset nearby_immediates_before_call_not_bounds"
    )
    blocks = writer("windows", "id build evidence ranges")
    union = set()
    for i, name, b, c in jobs(Path(args[0])):
        d = dis(b)
        funcs = drivers(b)
        observed = defaultdict(set)
        phase = defaultdict(set)
        by = defaultdict(set)
        totals = Counter()
        hits = Counter()
        reasons = defaultdict(set)
        tags = defaultdict(set)
        assert {x["mode"] for x in data[i]} == {
            "normal",
            "log",
            "reset",
            "fault",
            "service",
            "clear",
            "bulk",
            "lcd",
            "shutdown",
            "hidden",
        }
        for x in data[i]:
            counts = Counter()
            for tag, op, k, a, n in x["access"]:
                counts["r" if op == "R" else "w"] += n * (64 if op == "F" else 1)
                observed[k, op].add(a)
                phase[k, op].add(tag)
                if a >= 65536:
                    totals["upper"] += n * (64 if op == "F" else 1)
                    continue
                assert op != "F"
                hits[a, op] += n
                tags[a, op].add(tag)
                by[op].add(a)
                totals[op] += n
                events.writerow([i, tag, op, hex(k), hex(a), n])
            assert counts == Counter(x["bus"]), (i, x["mode"], counts, x["bus"])
            totals["peer"] += sum(x["peer"].values())
        sites = set()
        unknown = 0
        for k, s in d.items():
            if not s.startswith(("jal ", "j ")):
                continue
            f = int(s.split()[-1], 0) & 0x7FFFF
            if f not in funcs:
                continue
            op = funcs[f]
            sites.add((k, op))
            v = literal(d, k)
            if v is not None and v < 65536:
                by["literal"].add(v)
            obs = observed[k, op]
            if not obs and v is None:
                unknown += 1
                hint = [
                    f"{j:x} {d[j]}"
                    for j in range(k - 128, k + 8, 4)
                    if ", $zero, 0x" in d.get(j, "")
                ]
                missing.writerow([i, name, op, hex(k), " | ".join(hint)])
            calls.writerow(
                [
                    i,
                    name,
                    op,
                    hex(k),
                    "" if v is None else hex(v),
                    spans(obs),
                    " ".join(sorted(phase[k, op])),
                    d[k - 4],
                    d[k + 4],
                ]
            )
        for k, op in observed.keys() - sites:
            calls.writerow(
                [
                    i,
                    name,
                    op,
                    hex(k),
                    "indirect_or_tail",
                    spans(observed[k, op]),
                    " ".join(sorted(phase[k, op])),
                    "",
                    "",
                ]
            )
        for k in ("reset_FF", "log_touched", "log_reboot"):
            by["prior"].update(ranges(previous.get(name, {}).get(k, "")))
        cal = profiles()[sha256(b).hexdigest()]
        for x in cal["t"]["rows"]:
            for a in range(x["ee"], x["ee"] + (2 if x["field"] == "V gain" else 1)):
                by["calibration"].add(a)
                reasons[a].add(x["field"])
        if cal["marker"] is not None:
            by["service_flag"].add(cal["marker"])
            reasons[cal["marker"]].add("service flag")
        by["settings"].update(a for a, _ in masks(i))
        used = set().union(*by.values())
        for a in sorted(used):
            if a in by["settings"]:
                reasons[a].add("settings mask")
            if a in by["prior"]:
                reasons[a].add("prior maintenance")
            if a in by["literal"]:
                reasons[a].add("literal")
            cells.writerow(
                [
                    i,
                    name,
                    "U2" if a < 32768 else "U3",
                    hex(a),
                    hits[a, "R"],
                    hits[a, "W"],
                    " ".join(sorted(tags[a, "R"])),
                    " ".join(sorted(tags[a, "W"])),
                    " / ".join(sorted(reasons[a])),
                ]
            )
        union.update(used)
        by["all_evidence"] = used
        for key, v in by.items():
            blocks.writerow([i, name, key, spans(v)])
        ptrs = sum(b.count((BASE + f).to_bytes(4, "little")) for f in funcs)
        seen = by["R"] | by["W"]
        summary.writerow(
            [
                i,
                name,
                len(sites),
                sum(bool(observed[k]) for k in sites),
                unknown,
                ptrs,
                totals["R"],
                totals["W"],
                totals["upper"],
                totals["peer"],
                sum(a < 32768 for a in seen),
                sum(a >= 32768 for a in seen),
            ]
        )
    blocks.writerow(["*", "all", "combined", spans(union)])
    blocks.writerow(
        ["*", "all", "unclassified_not_free", spans(set(range(65536)) - union)]
    )
    for f in files:
        f.close()


if __name__ == "__main__":
    generate(sys.argv[1:])
