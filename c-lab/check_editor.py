"""Exercise the graphical draft editor using the loopback panel actions."""

from unified import Unified, CombinedServer, new_workspace, transaction, Path
from dashboard import request
from tempfile import TemporaryDirectory
from concurrent.futures import ProcessPoolExecutor
import sys, csv


def trial(i):
    with TemporaryDirectory() as td:
        p = Path(td) / "station"
        new_workspace(p, i)
        r = Unified(p, True)
        r.frequency(14050)
        r.features_on(1)
        r.advance(185)
        s = CombinedServer(0, True)

        def ask(action, **kw):
            return request(r, s, dict(action=action, generation=r.snapshot[1], **kw))

        def edit(op):
            return ask("lcd_edit", op=op)

        def capture(label):
            if i != 7:
                return
            from PIL import Image

            r.advance(100)
            Image.frombytes(
                "1", (240, 64), bytes(x ^ 255 for x in r.display_bitmap())
            ).resize((960, 256), Image.Resampling.NEAREST).save(
                Path(sys.argv[1]) / (label + ".png")
            )

        def open_page(page):
            r.advance(100)
            ask("explore")
            for _ in range(page - 1):
                ask("key", key=16)
            assert r.get(156) == page

        before = r.snapshot[2]
        open_page(1)
        edit("setup")
        edit("inc")
        capture("draft")
        ask("key", key=12)
        assert r.snapshot[2] == before and not r.get(169)
        open_page(1)
        edit("setup")
        for j in range(len(r.draft["items"])):
            if r.draft["items"][r.draft["sel"]][0] == "BEEP":
                break
            edit("next")
        else:
            raise ValueError(r.draft["items"][:9])
        edit("inc")
        edit("save")
        assert r.snapshot[2] != before
        open_page(1)
        edit("edit")
        edit("next")
        edit("inc")
        capture("antenna")
        old = r.snapshot[2]
        edit("save")
        assert r.snapshot[2] != old
        r.advance(100)
        ask("explore", khz=14050, ant=1, scope=1)
        edit("edit")
        a = r.draft["addr"]
        edit("inc")
        edit("next")
        edit("plus10")
        capture("memory")
        edit("next")
        edit("next")
        if not r.draft["values"][3]:
            edit("inc")
        old = r.snapshot[2]
        edit("save")
        assert (
            old[:a] == r.snapshot[2][:a]
            and old[a + 3 :] == r.snapshot[2][a + 3 :]
            and old != r.snapshot[2]
        )
        open_page(3)
        edit("edit")
        edit("plus10")
        capture("power")
        old = r.snapshot[2]
        edit("save")
        reopened = Unified(p, True)
        assert reopened.prefs["levels"]["0"] == 9 and reopened.snapshot[2] == old
        return [i, hex(a), "PASS"]


if __name__ == "__main__":
    with (
        ProcessPoolExecutor(4) as pool,
        open(Path(sys.argv[1]) / "editor.csv", "w", newline="") as f,
    ):
        w = csv.writer(f)
        w.writerow(["id", "atu_address", "result"])
        for row in pool.map(trial, range(37)):
            w.writerow(row)
            f.flush()
