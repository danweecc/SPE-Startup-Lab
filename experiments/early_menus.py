"""Run SPE-dash's menu jobs against stock LCD replies without a live serial port."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from pathlib import Path
import subprocess

from compat_lab import test as lab2
from core_matrix import jobs
from flash import stock_catalog
from rx28 import configured


def send(rig, code, ms):
    rig.send(bytes([85, 85, 85, 1, code, code]))
    rig.advance(rig.time + ms)


def request(rig, child, action, **args):
    """Exchange the Rust Device adapter's requests for actual command 0x80 frames."""
    def put(line):
        child.stdin.write(line + "\n")
        child.stdin.flush()

    restoring = action == "restoreAll" or args.pop("cached", False)
    before = bytes(rig.m.ee)
    rig.m.changes.clear()
    put(json.dumps(dict(action=action, **args)))
    frame = None
    keys = 0
    for _ in range(3500):
        line = child.stdout.readline()
        if not line:
            raise RuntimeError("Rust adapter exited")
        if line.startswith("="):
            changes = [hex(i) for i, (a, b) in enumerate(zip(before, rig.m.ee, strict=True)) if a != b]
            return dict(reply=json.loads(line[1:]), keys=keys, writes=len(rig.m.changes),
                        delta=changes, events=[x[1:] for x in rig.m.changes])
        if not line.startswith("@"):
            continue
        key = int(line[1:])
        if restoring and not key and frame is not None:
            put(frame.hex())
            continue
        if key == 255:
            rig.advance(rig.time + 1000)
        elif key:
            send(rig, key, 105 if restoring else 170)
            keys += 1
        start = len(rig.m.tx[1])
        send(rig, 128, 65)
        for _ in range(10):
            if len(rig.m.tx[1]) - start >= 371:
                break
            rig.advance(rig.time + 25)
        frame = bytes(rig.m.tx[1][start:])
        if len(frame) != 371 or not frame.startswith(bytes.fromhex("aaaaaa6a")):
            raise ValueError("Invalid LCD reply")
        put(frame.hex())
    raise RuntimeError("Menu job exceeded request limit")


def package(directory, i):
    path, = directory.rglob(stock_catalog()[i]["name"])
    job, = jobs(path)
    assert job[0] == i
    return job


def probe(job):
    rig = configured(job)
    counts = []
    with rig.cores():
        rig.advance(4500)
        for command in (0x90, 0x80, 0x90, 0x81, 0x90):
            start = len(rig.m.tx[1])
            send(rig, command, 500)
            counts.append(len(rig.m.tx[1]) - start)
    return counts


def trial(task):
    directory, adapter, output, i = task
    job = package(directory, i)
    rig = configured(job)
    records = {}
    with subprocess.Popen([adapter], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, encoding="utf8") as child:
        try:
            with rig.cores():
                rig.advance(4500)
                counts = []
                for _ in range(3):
                    start = len(rig.m.tx[1])
                    send(rig, 144, 350)
                    counts.append(len(rig.m.tx[1]) - start)
                records["status_bytes"] = counts
                records["compat"] = request(rig, child, "compat")
                records["read"] = request(rig, child, "readAll", choices=True)
            backup = records["read"]["reply"]
            if not backup["ok"]:
                raise ValueError(backup)
            # A separate board, with two 40 m assignments and both CAT sources changed.
            rig = configured(job)
            if i != 44:
                rig.m.ee[0x8005] = 0x24
                rig.m.ee[0x8019] = 0x25
                rig.m.ee[0x8029] = 1
                rig.m.ee[0x8044] = 7
            with rig.cores():
                rig.advance(4500)
                records["restore"] = request(rig, child, "restoreAll", backup=backup)
                if records["restore"]["reply"]["ok"]:
                    records["reread"] = request(rig, child, "readAll", cached=True)
            if "reread" in records:
                cold = configured(job)
                cold.m.ee[:] = bytes(rig.m.ee)
                with cold.cores():
                    cold.advance(4500)
                    records["cold"] = request(cold, child, "readAll", cached=True)
        finally:
            child.kill()
    (output / f"{i}.json").write_text(json.dumps(records, indent=1), encoding="utf8")
    return i


def summary(i, data):
    survey, read, restore = (data[k] for k in ("compat", "read", "restore"))
    backup = read["reply"]
    check = data.get("reread", {})
    after = check.get("reply", {})
    fields = ("model", "firmware", "active", "hardware", "scopes", "cat")
    match = bool(after.get("ok")) and all(after[k] == backup[k] for k in fields)
    cold = data.get("cold", {}).get("reply", {})
    persistent = bool(cold.get("ok")) and all(cold[k] == backup[k] for k in fields)
    return dict(id=i, file=stock_catalog()[i]["name"], status_bytes=sum(data["status_bytes"]),
                lab2=data["lab2"]["result"].get("kind", "connected"),
                library=backup["nearest"], survey=survey["reply"]["result"],
                pages=len(survey["reply"]["pages"]), survey_writes=survey["writes"],
                read_keys=read["keys"], read_writes=read["writes"],
                locked="|".join(backup["locked"]), restore_keys=restore["keys"],
                restore_writes=restore["writes"], changed_bytes=len(restore["delta"]),
                restored=int(restore["reply"]["ok"]), readback_equal=int(match),
                reread_writes=check.get("writes", ""), cold_match=int(persistent) if cold else "")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("library", type=Path)
    p.add_argument("adapter", type=Path)
    p.add_argument("server", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--workers", type=int, default=3)
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=False)
    ids = range(38, 45)
    rows = []
    with (a.output / "protocol.csv").open("w", newline="", encoding="utf8") as dst:
        w = csv.writer(dst, lineterminator="\n")
        w.writerow(["id", "before", "lcd_on", "during", "lcd_off", "after"])
        for i in (24, *ids, 4):
            folder = a.library if i in ids else Path(__file__).resolve().parents[1] / "firmware"
            w.writerow([i, *probe(package(folder, i))])
    with ProcessPoolExecutor(a.workers) as pool:
        tasks = [(a.library, a.adapter.resolve(), a.output, i) for i in ids]
        for i in pool.map(trial, tasks):
            path = a.output / f"{i}.json"
            data = json.loads(path.read_text(encoding="utf8"))
            data["lab2"] = lab2(package(a.library, i), None, a.server,
                                boot_ms=4500, warmup_steps=40000)
            path.write_text(json.dumps(data, indent=1), encoding="utf8")
            rows.append(summary(i, data))
    with (a.output / "menus.csv").open("w", newline="", encoding="utf8") as dst:
        w = csv.DictWriter(dst, rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
