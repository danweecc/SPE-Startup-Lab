"""Compare identical serial fixtures on stock and replacement virtual CPU2."""

import os, sys, csv, tempfile
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from settings import catalog, SIM, choices, defaults, edit_image, create, build
from settings_lab import Pair, jobs


def scenarios(i):
    def radio(name):
        rows = [
            x
            for x in choices(i)
            if x["radio"] == name
            and x["bit7"] != "1"
            and (name != "YAESU" or x["model_code"] in ("12", "13"))
        ]
        if not rows:
            return None
        row = rows[-1]
        return dict(radio=name, model=row["model"], option=row["option"], baud=9600)

    if "--widths" not in sys.argv:
        yield ("ICOM", "ICOM"), defaults(i)
    y = radio("YAESU")
    yield (
        ("KENWOOD", "YAESU" if y else "KENWOOD"),
        edit_image(
            i, defaults(i), dict(cat1=radio("KENWOOD"), cat2=y or radio("KENWOOD"))
        )[0],
    )


def response(name, khz):
    if name == "ICOM":
        return (
            bytes.fromhex("fefe00a400")
            + bytes.fromhex(f"{khz * 1000:010d}")[::-1]
            + b"\xfd"
        )
    return ("FA" + str(khz * 1000).zfill(11 if name == "KENWOOD" else 8) + ";").encode()


def run(job):
    out = []
    for names, data in scenarios(job[0]):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "lab.sqlite"
            create(path, job[0], data)
            r = Pair(None if "--replacement" in sys.argv else job, path)
            for side, name in enumerate(names):
                r.m.c.put(SIM + 164, side)
                ch = 1 - side
                if "--widths" in sys.argv and name != "YAESU":
                    continue
                for _ in range(650):
                    r.step()
                r.p.tx[ch].clear()
                for _ in range(2000):
                    r.step()
                poll = bytes(r.p.tx[ch])
                for width in [8, 9, 10, 11] if "--widths" in sys.argv else [0]:
                    khz = [14050, 7100][side] + width
                    frame = (
                        response(name, khz)
                        if not width
                        else f"FA{khz * 1000:0{width}d};".encode()
                    )
                    r.p.rx[ch].extend(frame)
                    if not "--replacement" in sys.argv:
                        r.p.flag(0x81040 if ch else 0x81030, 512 if ch else 1 << 27)
                    for _ in range(900):
                        r.step()
                    got = r.m.c.get(SIM + 4 * (35 + side))
                    out.append([job[0], side + 1, name, poll.hex(), khz, got])
    return out


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    build(watch=True)
    replacement = "--replacement" in sys.argv
    inputs = [(i,) for i in range(len(catalog()))] if replacement else jobs(Path(sys.argv[1]))
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "x", newline="") as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow(
            [
                "id",
                "input",
                "radio",
                "poll_1s_hex",
                "expected",
                "replacement" if replacement else "stock",
            ]
        )
        for rows in pool.map(run, inputs):
            w.writerows(rows)
            out.flush()
