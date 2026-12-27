"""Exercise replacement CPU1 persistence, then boot both stock applications."""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import csv, sys
from unified import Unified, new_workspace, transaction, SPANS
from stock_copy import stock_copy
from state_backup import routes
from core_matrix import jobs
from lab import Rig


def trial(job):
    i, name, b, c = job

    def boot(data):
        rig = Rig((b, c), data)
        rig.advance(2200)
        if any("CAT NONE" in s for s in rig.m.screen()):
            rig.advance(11200)
        return rig.m.screen(), bytes(rig.m.ee), dict(rig.m.eeops), dict(rig.p.eeops)

    with TemporaryDirectory() as td:
        src = Path(td) / "test"
        dst = Path(td) / "stock"
        from settings_store import create

        seed = Path(td) / "seed"
        new_workspace(seed, i)
        data = bytearray(transaction(seed)[2])
        if "--defaults" not in sys.argv:
            data[1] |= 4  # Request stock standby in this synthetic baseline.
        create(src, i, bytes(data))
        r = Unified(src, True)
        r.frequency(14050)
        r.advance(160)
        original = r.snapshot[2]
        cfg = transaction(src, {"cat1": {"baud": 19200}}, True)[2]
        r.persist(cfg)
        a = next(x for x in routes(sorted({s[4] for s in SPANS[i]})) if x % 64 < 62)
        changed = cfg[:a] + bytes([23, 81, 64]) + cfg[a + 3 :]
        r.persist(changed)
        assert changed != cfg and cfg != original and transaction(src)[2] == changed
        digest = stock_copy(src, dst)
        restored = transaction(dst)[2]
        assert restored == original and transaction(src)[2] == changed
        control = boot(original)
        candidate = boot(restored)
        assert control == candidate
        return [
            i,
            name,
            digest,
            sum(x != y for x, y in zip(original, changed)),
            sum(x != y for x, y in zip(original, candidate[1])),
            "Standby" in "".join(candidate[0]),
            "PASS",
        ]


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as out:
        w = csv.writer(out)
        w.writerow(
            "id build baseline_sha256 changed_bytes stock_boot_changes standby identical_to_control".split()
        )
        for row in pool.map(trial, jobs(Path(sys.argv[1]))):
            w.writerow(row)
            out.flush()
