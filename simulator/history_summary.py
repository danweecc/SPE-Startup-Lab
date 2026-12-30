"""Chronological comparison of measured loader defaults. No packages needed."""

import csv
from pathlib import Path


def read(name):
    with (Path(__file__).resolve().parents[1] / "evidence" / (name + ".csv")).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def summarize():
    fields = read("history-fields")
    guards = {r["id"]: r for r in read("history-guards")}
    boots = read("history-boots")
    caps = {r["id"]: r["menu_max"] for r in read("history-icom")}
    last = {}
    profiles = {"P0": {}, "RF": {}}
    curves = {}
    changes = []
    out = [
        "# Calibration by release",
        "",
        "The [February 2019 1.5K-FA supplement](PK3-2019.md) compares 73 calibration fields with July. Its CI-V menu maximum was not surveyed. The field-change CSV and the other historical studies retain their original 37 packages.",
        "",
        "See [test conditions and interpretation](HISTORY-37.md). P and R identify equal fallback vectors. Parentheses count changed cells since the preceding listed release of that model. T identifies an equal MAX curve. The last two columns give active overdrive timers in simulated milliseconds and the highest menu CI-V address in hex. Identities are decimal input bytes reaching Standby.",
        "",
    ]
    for spec in read("firmware-index-37"):
        i, m = spec["id"], spec["model"]
        g = guards[i]
        values = {
            x["field"]: int(x["fallback"])
            for x in fields
            if x["id"] == i and not (m.startswith("2K") and x["field"].endswith(" 10"))
        }
        if m not in last:
            out.extend(
                [
                    "## " + m,
                    "",
                    "| Package | Accepted | P0 | RF | P1 L/M/H | I offset/gain | V gain | MAX curve / cold reduction | Arm/gap | CI-V |",
                    "|---|---|---|---|---|---|---|---|---|---|",
                ]
            )
        prev, old = last.get(m, ("", {}))
        diff = [k for k, v in values.items() if old.get(k) != v]
        if prev:
            for k in diff:
                changes.append([m, prev, spec["file"], k, old.get(k, ""), values[k]])
        line = [
            spec["file"],
            " ".join(
                r["identity"]
                for r in boots
                if r["id"] == i and r["status"] == "Standby"
            ),
        ]
        for name, bucket in profiles.items():
            vec = tuple(sorted((k, v) for k, v in values.items() if k.startswith(name)))
            assert len(vec) == (30 if m.startswith("2K") else 33)
            tag = name[0] + str(bucket.setdefault(vec, len(bucket) + 1))
            if prev:
                tag += " (" + str(sum(k.startswith(name) for k in diff)) + ")"
            line.append(tag)

        def fmt(keys, values=values):
            return "/".join(str(values[k]) for k in keys if k in values) or "-"

        curve = curves.setdefault(g["steps"], len(curves) + 1)
        line.extend(
            [
                fmt(["P1 LOW", "P1 MID", "P1 MAX"]),
                fmt(["I offset", "I gain"]),
                fmt(["V gain"]),
                f"T{curve} / {g['cold']}",
                g["arm"] + "/" + g["gap"],
                format(int(caps[i]), "02X") if int(caps[i]) else "-",
            ]
        )
        if spec["file"] == "29_07_19_A.pk3":
            # The paired trial verified identical calibration defaults and MAX
            # curves. Keep the published 37-build field-change series intact.
            feb = ["[13_02_19_B.pk3](PK3-2019.md)", "15 25", *line[2:8], "500/250", "Unsurveyed"]
            out.append("| " + " | ".join(feb) + " |")
            line[2:4] = [tag + " (0)" for tag in line[2:4]]
        out.append("| " + " | ".join(line) + " |")
        last[m] = (spec["file"], values)
    out.extend(
        [
            "",
            "## MAX steps",
            "",
            "Each pair gives the first temperature input and resulting P0 code with a starting code of 120. The final step holds through input 150.",
            "",
        ]
    )
    for steps, num in curves.items():
        out.append(f"* T{num}  `{steps}`")
    return "\n".join(out) + "\n", changes


if __name__ == "__main__":
    text, changes = summarize()
    Path("docs/history-timeline.md").write_text(text, encoding="utf8")
    with open("evidence/history-changes.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["model", "previous", "file", "field", "before", "after"])
        w.writerows(changes)
