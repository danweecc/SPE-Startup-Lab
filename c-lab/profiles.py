"""Compile the public research tables into flash, without reading SPE images."""

from pathlib import Path
import csv, json

ROOT = Path(__file__).resolve().parent.parent / "evidence"


def generate(path):
    def load(name):
        with (ROOT / name).open() as f:
            return list(csv.DictReader(f))

    # CPU1 may resolve a shared stock application pair to more than one
    # board. Only explicit, non-erased EEPROM codes are evidence.
    entries = json.loads((ROOT / "builds-lab.json").read_text())
    with (ROOT.parent / "hardware/admission-study/identities.csv").open() as f:
        identities = list(csv.DictReader(f))
    with (path.parent / "identity.inc").open("w") as f:
        for entry in entries:
            pair = tuple(x["sha"] for x in entry["images"])
            siblings = [r for r in entries if tuple(x["sha"] for x in r["images"]) == pair]
            choices = [(int(x["identity"]), r["id"]) for r in siblings for x in identities
                       if x["build"] == r["name"] and int(x["identity"]) != 255]
            assert 0 < len(choices) <= 8
            address = 179 if entry["name"].endswith(".pk1") else 156
            print("{%d,%d,{" % (address,len(choices)) +
                  ",".join("{%d,%d}" % c for c in choices) + "}},", file=f)

    with (ROOT.parent / "hardware/power-study/power-path.csv").open() as f:
        defaults = {
            r["build"]: r
            for r in csv.DictReader(f)
            if r["case"] == "default" and r["step"] == "0"
        }
    with (path.parent / "p1.inc").open("w") as out_file:
        for entry in json.loads((ROOT / "builds-lab.json").read_text()):
            row = defaults[entry["name"]]
            print(
                "{" + ",".join(row[k] or "0" for k in ("low", "mid", "max")) + "},",
                file=out_file,
            )
    drives = {}
    for r in load("history-fields.csv"):
        if r["field"].startswith("P0 "):
            _, level, band = r["field"].split()
            drives[int(r["id"]), level, int(band)] = int(r["fallback"])
    with (path.parent / "p0.inc").open("w") as f:
        for i in range(len(defaults)):
            levels = []
            for level in ("LOW", "MID", "MAX"):
                codes = [
                    drives[i, level, k] if i != 24 or k < 10 else 0 for k in range(11)
                ]
                levels.append("{" + ",".join(map(str, codes)) + "}")
            print("{" + ",".join(levels) + "},", file=f)
    with (ROOT.parent / "hardware/p0-study/stock.csv").open() as f:
        paths = {(int(r["id"]), int(r["level"])): r for r in csv.DictReader(f)}
    with (path.parent / "p0_temp.inc").open("w") as f:
        for i in range(len(defaults)):
            print("{", file=f)
            for level in range(2 if i == 25 else 3):
                row = paths[i, level]
                changes = dict(tuple(map(int, p.split("="))) for p in row["steps"].split())
                assert max(changes) <= 35 and changes[max(changes)] == 0
                curve = [int(bool(row["extra"]))]
                for t in range(35):
                    curve.append(changes.get(t, curve[-1]))
                print("{" + ",".join(map(str, curve)) + "},", file=f)
            print("},", file=f)
    rows = load("cat-choices.csv")
    atu = load("atu-ranges-29.csv") + load("atu-ranges-extra.csv")
    blocks = {}
    out = []
    profiles = []
    for i in range(len(json.loads((ROOT / "builds-lab.json").read_text()))):
        radios = [r for r in rows if int(r["id"]) == i]
        ranges = [r for r in atu if int(r["id"]) == i and r["status"] != "special"]
        family = radios[0]["file"][-1]
        model = {"1": "20K", "2": "13K", "3": "15K", "4": "15T", "5": "10T"}[family]
        bands = 10 if i == 24 else 11 if family == "1" else 12
        layout = (
            max(int(r["civ_max"]) for r in radios)
            | (bands << 8)
            | (int(any(r["bit7"] for r in radios)) << 16)
        )
        radio = []
        for r in radios:
            title = " ".join(
                s
                for s in (
                    r["radio"],
                    r["model"],
                    ("PASSIVE" if r["bit7"] == "1" else "POLL") if r["bit7"] else "",
                )
                if s and s != "ALL"
            )
            radio.append(
                (
                    int(r["code"]) + 128 * int(r["bit7"] or 0),
                    (2 if r["radio"] == "TEN-TEC" else 1) if r["model_code"] else 0,
                    int(r["model_code"] or 0),
                    int(r["baud_index_offset"] or 0),
                    int(r["civ_max"]),
                    json.dumps(title[:24]),
                )
            )

        def block(kind, items):
            key = (kind, tuple(items))
            if key not in blocks:
                name = "table" + str(len(blocks))
                blocks[key] = name
                out.append(
                    "static const struct "
                    + kind
                    + " "
                    + name
                    + "[]={"
                    + ",".join("{" + ",".join(map(str, row)) + "}" for row in items)
                    + "};"
                )
            return blocks[key]

        windows = [
            tuple(
                int(r[k]) for k in ("low", "high", "hold_low", "hold_high", "selector")
            )
            for r in ranges
        ]
        assert windows and 0 < len(radio) < 64
        profiles.append(
            f"{{{layout},{int.from_bytes(model.encode(), 'little')},{len(radio)},{block('radio', radio)},{len(windows)},{block('window', windows)}}}"
        )
    out.append("const struct profile profiles[PROFILE_COUNT]={" + ",".join(profiles) + "};")
    path.write_text("\n".join(out), encoding="ascii")
