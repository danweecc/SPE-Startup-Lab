"""Real original guests, emulated counters and comparator pins. No host devices."""

from switch_study import (
    rig,
    lines,
    jobs,
    key,
    cat,
    SimpleNamespace,
    Path,
    ProcessPoolExecutor,
)
import sys, csv, json


def counter_setup(r, i):
    m = r.m
    m.ee[0x8029] = 0 if i in (3, 9, 11, 12, 13, 14, 20, 21, 29, 30, 31, 32, 33) else 7
    m.ee[0x80DF] = m.ee[0x80D9] = 0
    q = SimpleNamespace(khz=0, forward=False, drive=False)
    q.update = lambda rig: rig.board.inject(q)
    r.plant = q
    r.board.counter = True
    return q


def inputs(job, kind):
    i, name, *_ = job
    r = rig(job)
    m = r.m
    counter = kind == "counter"
    if counter:
        q = counter_setup(r, i)
    r.advance(2200)
    if any("CAT NONE" in line for line in m.screen()):
        r.advance(9000)
    if counter and any("Standby" in s for s in m.screen()):
        key(r, 13)
    if not counter:
        cat(r, 14050)
    r.advance(r.time + 500)
    rows = []

    def phase(label, duration):
        t = r.time
        last = None
        paths = []
        first_warning = last_warning = None
        tx = len(m.tx[1])
        while r.time < t + duration:
            if r.time == t + duration - 140:
                key(r, 144)
            r.step()
            if (
                label == "held"
                and (r.time - t) % 5 == 0
                and "WARNING" in " ".join(m.screen()[:3])
            ):
                first_warning = first_warning or r.time - t
                last_warning = r.time - t
            current = lines(r)
            if current != last:
                paths.append([r.time - t, *current])
            last = current
        pkt = bytes(m.tx[1][tx:])
        off = pkt.rfind(b"\xaa\xaa\xaaC")
        frame = pkt[off : off + 76] if off >= 0 else b""
        fields = (
            frame[4:71].decode("ascii", "replace").split(",")
            if len(frame) == 76
            and sum(frame[4:71]) == int.from_bytes(frame[71:73], "little")
            else []
        )
        rows.append(
            dict(
                id=i,
                build=name,
                case=kind,
                first_warning=first_warning,
                last_warning=last_warning,
                step=label,
                slot=last[6] & 127,
                k_out=last[4],
                pins=(m.port.get(0, 0) >> 14) & 3,
                mode="".join(fields[2:4]),
                alarm="".join(fields[18:20]),
                lcd=" | ".join(x.strip(" ~") for x in m.screen() if x.strip(" ~")),
                path=paths,
            )
        )

    if counter:
        r.setptt(1)
        r.advance(r.time + 160)
        for f in [
            14060,
            14050,
            14048,
            14040,
            14038,
            14050,
            14058,
            14060,
            7140,
            7160,
            7140,
        ]:
            q.forward = q.drive = True
            m.adc[0] = m.adc[2] = 250
            q.khz = f
            phase(f, 600)
        q.forward = q.drive = False
        m.adc[0] = m.adc[2] = 0
        r.setptt(0)
        phase("release", 600)
    else:
        if kind.endswith("idle"):
            key(r, 13)
        phase("initial", 400)
        if kind.endswith("tx") or kind.endswith("rf"):
            r.setptt(1)
        if kind.endswith("rf"):
            m.adc[0] = m.adc[2] = 250
        phase("baseline", 300)
        if kind.startswith("drive"):
            r.board.faults.add("Drive trip")
        if kind.startswith("swr"):
            r.board.faults.add("SWR trip")
        phase("held", 5000 if kind == "swrlongrf" else 1500)
        r.board.faults.clear()
        m.adc[0] = m.adc[2] = 0
        r.setptt(0)
        phase("clear", 650)
    return rows


def one(arg):
    return inputs(*arg)


if __name__ == "__main__":
    root, out, n, *cases = sys.argv[1:]
    with (
        ProcessPoolExecutor(int(n)) as pool,
        open(out + ".csv", "w", newline="") as f,
        open(out + ".jsonl", "w") as log,
    ):
        w = None
        builds = list(jobs(Path(root)))
        for results in pool.map(one, [(j, c) for c in cases for j in builds]):
            for x in results:
                print(json.dumps(x), file=log)
                del x["path"]
                if not w:
                    w = csv.DictWriter(f, fieldnames=list(x))
                    w.writeheader()
                w.writerow(x)
            f.flush()
            log.flush()
