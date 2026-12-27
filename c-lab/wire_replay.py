"""Read-only report comparison on matching synthetic images. Backlight controls are volatile."""

from pair_diff import (
    Path,
    TemporaryDirectory,
    new_workspace,
    transaction,
    Unified,
    configured,
    jobs,
    ProcessPoolExecutor,
)
import sys, csv


def check(command, data):
    if not data:
        return "silent"
    if data[:3] == b"\xaa" * 3:
        if (
            command == 0x90
            and len(data) >= 76
            and data[3] == 67
            and sum(data[4:71]) == int.from_bytes(data[71:73], "little")
            and data[73:76] == b",\r\n"
        ):
            return "status"
        if (
            command == 0x80
            and len(data) >= 371
            and data[3] == 106
            and sum(data[8:369]) + 1 == int.from_bytes(data[369:371], "little")
        ):
            return "lcd"
        if (
            command == 0x81
            and len(data) == 8
            and data[3:6] == bytes([2, 253, 2])
            and data[6] <= 7
            and data[7] == data[6] + 2
        ):
            return "input"
        if (
            command == 0x94
            and len(data) in (9, 10)
            and data[3] == 2
            and data[-2:] == b"\r\n"
            and sum(data[4:6]) == int.from_bytes(data[6:-2], "little")
        ):
            return "serial"
        if data[3:] == bytes([1, command, command]):
            return "echo"
    if command == 0x99 and data.startswith(b"BAND,") and data.endswith(b"\nS"):
        return "table"
    return "other"


def run(job):
    i, n, *_ = job
    with TemporaryDirectory() as d:
        p = Path(d) / "trial.db"
        new_workspace(p, i)
        orig = configured(job, True, True)
        orig.m.ee[:] = transaction(p)[2]
        orig.advance(2200)
        rep = Unified(p)
        rep.frequency(7140)
        rep.advance(110)
        rows = []
        for k in [0x90, 0x80, 0x81, 0x83, 0x82, 0x94, 0x99]:
            row = [i, n, hex(k)]
            for r in [orig, rep]:
                before = bytes(r.m.ee)
                start = len(r.m.tx[1])
                r.send(bytes([85, 85, 85, 1, k, k]))
                # CPU UART output can span many slices. A 150 ms cutoff
                # split one 371-byte LCD reply across two observations.
                prev, quiet = start, 0
                for tick in range(80):
                    r.advance((r.time if r is orig else 0) + 25)
                    size = len(r.m.tx[1])
                    quiet = quiet + 1 if prev == size else 0
                    prev = size
                    if quiet >= 4 and (size > start or tick >= 11):
                        break
                b = bytes(r.m.tx[1][start:])
                row.extend(
                    [check(k, b), len(b), sum(x != y for x, y in zip(before, r.m.ee))]
                )
            rows.append(row)
        return rows


if __name__ == "__main__":
    with (
        ProcessPoolExecutor(int(sys.argv[3])) as pool,
        open(sys.argv[2], "w", newline="") as out,
    ):
        w = csv.writer(out)
        w.writerow(
            "id build command original bytes_original eeprom_delta_original replacement bytes_replacement eeprom_delta_replacement".split()
        )
        for rows in pool.map(run, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            out.flush()
