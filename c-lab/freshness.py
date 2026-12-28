"""Drop one CPU2 report class at a time, keeping all other traffic live."""
from collections import deque
from dual_trials import (Path, ProcessPoolExecutor, TemporaryDirectory, Unified,
                         catalog, csv, new_workspace, sys)


class Filter(deque):
    drop = None
    lost = 0
    frozen = None
    replay = False

    def append(self, word):
        if word >> 26 == self.drop:
            self.lost += 1
            if self.frozen is None:
                self.frozen = word
            word = self.frozen if self.replay else 0
        super().append(word)


def trial(args):
    i, tag = args
    with TemporaryDirectory() as td:
        path = Path(td) / "station"
        new_workspace(path, i)
        r = Unified(path, True, strict=True)
        r.frequency(7140)
        r.advance(250)
        r.panel_press(13)
        r.advance(300)
        r.dual_ptt(1, 1, 2)
        r.advance(100)
        assert r.mode == "TX", (i, r.mode)
        wire = r.m.spi = Filter(r.m.spi)
        wire.replay = "--repeat" in sys.argv
        wire.drop = tag
        start = r.time
        for _ in range(40):
            r.step()
            if r.mode == "FAULT":
                break
        delay = r.time - start
        wire.drop = None
        r.advance(40)
        assert wire.lost and r.mode == "FAULT" and delay <= (15 if wire.replay else 12), (i, tag, delay, r.mode, wire.lost)
        assert not r.get(992) and r.get(988) == 3
        assert not r.m.report()["permit"] and not r.p.report()["permit"]
        return [catalog()[i]["name"], tag, wire.lost, delay, r.mode]


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build tag affected fault_ms after_resume".split())
        for row in pool.map(trial, [(i, tag) for i in range(37) for tag in (2,5,6,7,16)]):
            w.writerow(row)
            f.flush()
