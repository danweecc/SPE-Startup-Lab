"""Create or reopen a virtual ATU memory. Never connects to a device."""

import argparse, json
from pathlib import Path
from dynamic import GUARDS, build, persistent
from settings_store import create, SIZE
from flash import catalog


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("workspace", type=Path)
    p.add_argument("action", choices=("new", "tune", "recall"))
    p.add_argument("--profile", type=int)
    p.add_argument("--identity", type=int)
    p.add_argument("--khz", type=int, default=14050)
    p.add_argument("--antenna", type=int, choices=range(1, 7), default=1)
    p.add_argument(
        "--scope",
        type=int,
        choices=(0, 1),
        default=0,
        help="0/1 means A/B or input 1/2 on pk1",
    )
    p.add_argument("--r", type=float, default=82.81448)
    p.add_argument("--x", type=float, default=27.41153)
    p.add_argument("--previous", type=int, choices=range(276), metavar="SLOT")
    a = p.parse_args()
    if a.action == "new":
        if (a.profile, a.identity) not in GUARDS:
            p.error("select a measured profile and post-boot identity")
        image = bytearray([255]) * SIZE
        image[156] = a.identity
        create(a.workspace, a.profile, bytes(image))
        print(catalog()[a.profile]["name"], a.workspace)
        return
    if not a.workspace.is_file():
        p.error("create a workspace first")
    if a.profile is not None or a.identity is not None:
        p.error("profile and identity belong to new only")
    if not (0 < a.r < 10000 and abs(a.x) < 10000 and 1 <= a.khz <= 65000):
        p.error("invalid virtual stimulus")
    build(quiet=True)
    row, rev = persistent(
        a.workspace,
        recall=a.action == "recall",
        f=a.khz,
        z=complex(a.r, a.x),
        ant=a.antenna,
        bank=a.scope,
        previous=a.previous,
    )
    print(json.dumps(dict(row, revision=rev), indent=2))
    if not row["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
