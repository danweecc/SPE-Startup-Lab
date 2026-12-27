"""Disposable internal journal and compatible stock handoff across paired applications."""

from check_stock import (
    Path,
    TemporaryDirectory,
    Unified,
    new_workspace,
    SPANS,
    transaction,
    routes,
    Rig,
    jobs,
    ProcessPoolExecutor,
    sys,
    csv,
)
from page_bus import RESERVE, BASE
from stock_copy import internal_clone, stock_copy
from settings_store import create, update
from hashlib import sha256


def trial(job):
    i, name, b, c = job

    def boot(data):
        rig = Rig((b, c), data)
        rig.advance(2200)
        return rig.m.screen(), bytes(rig.m.ee), dict(rig.m.eeops), dict(rig.p.eeops)

    with TemporaryDirectory() as temp:
        root = Path(temp)
        seed, src, lab, full, compat = [
            root / f for f in ("seed", "src", "lab", "full", "compat")
        ]
        new_workspace(seed, i)
        original = bytearray(transaction(seed)[2])
        original[1] |= 4
        original[RESERVE] = bytes(range(256)) * 41
        original = bytes(original)
        create(src, i, original)
        internal_clone(src, lab)

        def start():
            r = Unified(lab, True)
            r.frequency(14050)
            r.advance(160)
            assert r.pages.internal
            return r

        r = start()
        cfg = transaction(
            lab,
            {"cat1": {"baud": 19200}, "cat2": {"baud": 19200}, "set": {"beep": True}},
            True,
        )[2]
        a = next(x for x in routes(sorted({s[4] for s in SPANS[i]})) if x % 64 < 62)
        changed = cfg[:a] + bytes([23, 81, 64]) + cfg[a + 3 :]
        r.persist(changed)
        assert any(BASE + 128 <= a < BASE + 0x2100 for _, a, _ in r.pages.trace)
        saved = r.snapshot[2]
        assert saved[RESERVE] != original[RESERVE] and len(set(saved[RESERVE])) > 1
        r = start()
        assert bytes(r.m.ee) == saved
        after = transaction(lab, {"cat2": {"baud": 9600}}, True)[2]
        r.persist(after)
        assert any(a >= BASE + 0x2100 for _, a, _ in r.pages.trace)
        final = r.snapshot[2]
        r = start()
        assert bytes(r.m.ee) == final
        stock_copy(lab, full)
        stock_copy(lab, compat, True)
        returned = transaction(compat)[2]
        expected = bytearray(after)
        expected[RESERVE] = original[RESERVE]
        assert returned == bytes(expected) and returned != original
        assert transaction(full)[2] == transaction(src)[2] == original
        assert transaction(lab)[2] == final
        baseline = boot(original)
        exact = boot(transaction(full)[2])
        kept = boot(returned)
        assert exact == baseline and "Standby" in "".join(kept[0])
        edits = [k for k in range(len(original)) if original[k] != returned[k]]
        lost = [k for k in edits if kept[1][k] != returned[k]]
        assert not lost, (i, lost)
        assert kept[1][RESERVE] == original[RESERVE]
        return [
            i,
            name,
            len(edits),
            sha256(original[RESERVE]).hexdigest(),
            len(lost),
            "PASS",
        ]


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "id build retained_bytes restored_U3_interval_sha256 lost_on_boot result".split()
        )
        for row in pool.map(trial, jobs(Path(sys.argv[1]))):
            w.writerow(row)
            f.flush()
