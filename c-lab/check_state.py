"""Exercise replacement configuration and telemetry on every virtual profile."""

from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ProcessPoolExecutor
import json
from unified import Unified, new_workspace, transaction, SPANS, CombinedServer
import state_backup as b
from settings_store import checkpoint
from serial_stress import frame
from binascii import crc_hqx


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
        for op, kind in [(160, 1), (161, 2), (162, 1), (161, 1)]:
            start = len(r.m.tx[1])
            r.send(frame(op))
            r.advance(6)
            data = bytes(r.m.tx[1][start:])
            assert (
                data[:4] == b"SP\x01" + bytes([kind])
                and len(data) == int.from_bytes(data[4:6], "little") + 20
                and crc_hqx(data[:-2], 65535) == int.from_bytes(data[-2:], "little")
            ), (i, data)
        assert any(r.display_bitmap())
        s = CombinedServer(0, True)
        try:

            def call(a, **q):
                return s.request(r, dict(action="config_" + a, **q))

            size = call("export")
            s.upload.extend(s.download)
            assert not call("preview")["changed"]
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
            for assignment in json.loads(s.download)["assignments"]:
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
            info = call("preview")
            assert (
                info["atu_changed"] == len(addrs)
                and info["atu_cleared"] == 1
                and {"cat1", "cat2", "flags", "controls", "assignments"}
                <= set(info["changed"])
            ), info
            assert call("restore", confirmation=info["confirmation"])["verified"]
            assert transaction(p)[2] == base and r.m.ee == base
            return dict(profile=i, records=len(addrs), bytes=size, verified=True)
        finally:
            s.close()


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
