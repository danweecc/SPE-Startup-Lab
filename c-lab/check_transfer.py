"""Exercise replacement configuration and telemetry on every virtual profile."""

from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ProcessPoolExecutor
import json
from unified import Unified, new_workspace, transaction, SPANS
import state_backup as b
from settings_store import checkpoint


def run(i):
    with TemporaryDirectory() as td:
        p = Path(td) / "state"
        new_workspace(p, i)
        _, n, e = transaction(p)[:3]
        slots = sorted({row[4] for row in SPANS[i]})
        addrs = list(b.routes(slots))
        assert len({k + j for k in addrs for j in range(3)}) == 3 * len(addrs)
        base = bytearray(e)
        for k in addrs:
            base[k : k + 3] = bytes([k % 128, k % 256, 67])
        base[addrs[0] : addrs[0] + 3] = b"\xff" * 3
        checkpoint(p, i, n, base)
        r = Unified(p, True)
        r.frequency(14050)
        r.features_on(3)
        r.advance(150)
        from serial_config import Link, Local

        r.m.dispatch.baud[1] = 115200
        start = r.time
        link = Link(Local(r))
        blob = link.export()
        read = r.time - start
        assert (
            json.loads(blob)["packed"]
            == json.loads(b.export(r.snapshot, SPANS))["packed"]
        )
        _, n, e = transaction(
            p,
            {
                "cat1": {"baud": 4800},
                "cat2": {"baud": 4800},
                "set": {"beep": True, "light": 7, "contrast": 9},
            },
        )[:3]
        image = bytearray(e)
        # Seed a changed assignment in each scope independently of menu visibility.
        for assignment in json.loads(blob)["assignments"]:
            if assignment["index"] == 0:
                a = int(assignment["offset"], 16)
                image[a] = (image[a] & 15) | 0x30
        for k in addrs:
            image[k : k + 3] = b"\x01\x02\x00"
        image[-1] ^= 1
        base[-1] ^= 1
        checkpoint(p, i, n, image)
        r.reload()
        r.advance(100)
        link.info()
        info, out = link.preview(blob)
        assert (
            info["atu_changed"] == len(addrs)
            and info["atu_cleared"] == 1
            and {"cat1", "cat2", "controls", "flags", "assignments"}
            <= set(info["changed"])
        ), info
        started = r.time
        link.upload(out)
        elapsed = r.time - started
        r.advance(90)
        assert transaction(p)[2] == base and r.m.ee == base
        assert r.mode == "STANDBY" and not any(r.info()["watchdog"])
        return dict(
            profile=i,
            records=len(addrs),
            size=len(out),
            cycles=dict(r.pages.stats),
            peak_wear=max(r.pages.wear.values()),
            read_ms=read,
            restore_verify_ms=elapsed,
            verified=True,
        )


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        jobs = [pool.submit(run, i) for i in range(37)]
        for i, j in enumerate(jobs):
            try:
                print(json.dumps(j.result()), flush=True)
            except Exception as exc:
                print(i, repr(exc), flush=True)
        for j in jobs:
            j.result()
