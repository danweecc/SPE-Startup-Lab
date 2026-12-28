"""Supervised replacement pair, two independent synthetic key lines."""

from collections import deque

from link_trials import (
    SIM,
    Path,
    ProcessPoolExecutor,
    TemporaryDirectory,
    Unified,
    VirtualPA,
    catalog,
    csv,
    new_workspace,
    sys,
    uart,
)


class Wire(deque):
    stale = False
    corrupt = 0

    def append(self, w):
        if self.stale and w >> 26 == 60 and w & 8:
            w &= ~(255 << 16)
            self.corrupt += 1
        super().append(w)


def trial(i):
    rows = []
    name = catalog()[i]["name"]
    for side in (1, 2):
        with TemporaryDirectory() as td:
            path = Path(td) / "dual.db"
            new_workspace(path, i)
            r = Unified(path, True, strict="--strict" in sys.argv)
            r.frequency(7100)
            r.advance(150)
            r.pa = VirtualPA(name, 8, 0.5, 25, supervised=True)
            r.pa.bridge = True
            r.dual_ptt(0, 1, 2)
            if "--board" in sys.argv or "--strict" in sys.argv:
                r.peer_board()
            r.advance(60)
            if side == 2:
                uart(r, 1)
                r.advance(160)
            uart(r, 13)
            r.advance(350)
            wire = r.m.partner.spi = Wire(r.m.partner.spi)
            for case, keys in [
                ("other", 3 - side),
                ("idle", 0),
                ("key", side),
                ("both", 3),
                ("tail", side),
                ("clear", 0),
                ("conflict", 8 | side),
                ("resolved", side),
                ("off", 0),
                ("stale", side),
                ("fresh", side),
                ("swap", 3 - side),
            ]:
                r.dual_ptt(keys & 3, 1, 1 if keys & 8 else 2)
                masks = set()
                wire.stale = case == "stale"
                wire.corrupt = 0
                for tick in range(1300 if case == "fresh" else 100):
                    r.step()
                    mask = r.p.c.get(SIM + 988 * 4)
                    if "--board" in sys.argv or "--strict" in sys.argv:
                        assert r.board_status()["mask"] == mask
                    masks.add(mask)
                    if case == "fresh" and tick >= 100:
                        assert r.mode == "TX" and mask == side and r.get(988) == side, (
                            name,
                            side,
                            tick,
                            r.mode,
                            mask,
                            r.get(988),
                        )
                rows.append(
                    [
                        name,
                        side,
                        case,
                        r.get(37),
                        r.get(41),
                        r.mode,
                        r.get(988),
                        mask,
                        wire.corrupt,
                        "/".join(map(str, sorted(masks))),
                        r.m.report()["fault"],
                        r.p.report()["fault"],
                    ]
                )
    return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build side case owner selected mode ack mask corrupt observed fault1 fault2".split()
        )
        for rows in pool.map(trial, range(len(catalog()))):
            w.writerows(rows)
            f.flush()
