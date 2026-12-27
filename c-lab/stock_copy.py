"""Create a separate simulator workspace from the verified generation-zero image."""

import argparse
from pathlib import Path
from hashlib import sha256
import settings
from settings_store import update, create
from durable_loader import session
from page_bus import pending
from recovery import verify, pack


def internal_clone(source, destination):
    # Fresh disposable copy only. Save all original bytes before provisioning.
    from page_bus import RESERVE

    with session(source) as db:
        if (
            pending(db)
            or db.execute(
                "SELECT 1 FROM sqlite_master WHERE name='internal_u3'"
            ).fetchone()
        ):
            raise ValueError("requires a clean external-journal source")
    i, n, data, _ = update(source)
    create(destination, i, data)

    def provision(i, n, old):
        b = bytearray(old)
        b[RESERVE] = bytes([255]) * (RESERVE.stop - RESERVE.start)
        return bytes(b), []

    update(destination, provision)
    with session(destination) as db:
        db.execute("CREATE TABLE internal_u3(version INTEGER)")
    return sha256(data).hexdigest()


def stock_copy(source, destination, compatible=False):
    # Offline only. No write to the modified workspace or the stock baseline.
    with session(source) as db:
        if pending(db):
            raise ValueError("pending journal: reopen Unified for recovery first")
    baseline = update(source, original=True)
    current = update(source)
    verify(current, pack(baseline))
    if compatible:
        from state_backup import plan, export
        from unified import SPANS

        _, target = plan(baseline, SPANS, export(current, SPANS))
        baseline = (baseline[0], 0, target, [])
    create(destination, baseline[0], baseline[2])
    if update(destination)[:3] != baseline[:3]:
        raise RuntimeError("stock copy readback mismatch")
    return sha256(baseline[2]).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--internal-clone", action="store_true")
    group.add_argument("--compatible", action="store_true")
    args = parser.parse_args()
    print(
        internal_clone(args.source, args.destination)
        if args.internal_clone
        else stock_copy(args.source, args.destination, args.compatible)
    )
