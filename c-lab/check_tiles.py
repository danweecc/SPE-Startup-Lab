"""Offline tests of CPU1's actual PMP output during serial and IRQ load."""

from serial_stress import traffic, feed, check, queue, catalog
from check_editor import (
    Unified,
    CombinedServer,
    request,
    new_workspace,
    Path,
    TemporaryDirectory,
    ProcessPoolExecutor,
    sys,
    csv,
)
from test_irq import pulse
from phase_replay import symbols


def trial(i):
    with TemporaryDirectory() as td:
        path = Path(td) / "station"
        new_workspace(path, i)
        r = Unified(path, True)
        r.features_on(1)
        r.frequency(14100)
        b = r.m.panel_bus
        d = b.d
        checks = 0

        def match(label, ms=180):
            nonlocal checks
            r.advance(ms)
            assert (
                r.get(253) == r.get(134) != 0 and r.lcd_bitmap() == r.display_bitmap()
            ), (
                i,
                label,
                r.get(253),
                r.get(134),
                r.get(252),
                r.get(254),
                r.mode,
                d.early,
            )
            checks += 1
            return r.get(254)

        assert match("standby", 240) == 1
        n = d.accepted
        match("idle", 75)
        assert n == d.accepted

        def changed(label, fn):
            t = r.time
            start = r.get(253)
            fn()
            for _ in range(550):
                r.step()
                if r.get(253) != start:
                    delay = r.time - t
                    assert r.lcd_bitmap() == r.display_bitmap(), (label, i)
                    return delay
            raise AssertionError((i, label, r.mode, r.get(252)))

        retune = changed("retune", lambda: r.frequency(14102))
        match("settle")
        partial = r.lcd_bitmap()
        flip = changed("invert", lambda: r.lcd_dark(True))
        match("dark")
        r.lcd_dark(False)
        match("light")
        assert partial == r.lcd_bitmap(), ("partial versus full composition", i)
        s = CombinedServer(0, True)
        s.close()

        def ask(action, **kw):
            return request(r, s, dict(action=action, generation=r.snapshot[1], **kw))

        ask("explore")
        pages = []
        for page in range(1, 5):
            if page != 1:
                ask("key", key=16)
            pages.append(match("explorer" + str(page), 230))
            assert r.get(156) == page
            if page == 1:
                ask("lcd_edit", op="setup")
                pages.append(match("editor", 230))
                ask("lcd_edit", op="discard")
                ask("explore")
        ask("explore")
        match("return", 240)
        r.put(111, 17)
        pages.append(match("menu", 240))
        assert r.mode == "MENU", (i, r.mode)
        r.put(111, 12)
        match("exit", 240)
        assert r.mode == "STANDBY", (i, r.mode)
        traffic(r)
        begin = d.accepted
        cat = None
        delays = []
        pending = None
        seen = []
        r.m.dispatch.profile()
        for j in range(400):
            feed(r, j)
            if j % 80 == 0:
                r.lcd_dark((j // 80) % 2 == 0)
                r.put(111, 0x83 if r.get(119) else 0x82)
                pending = (j, r.get(119))
            if j % 40 == 12:
                pulse(r, 1 if j % 80 == 12 else 2)
            r.step()
            if cat is None and (r.get(35), r.get(36)) == (14060, 7140):
                cat = (j + 1) / 2
            if pending and r.get(119) != pending[1]:
                delays.append((j - pending[0] + 1) / 2)
                pending = None
            if len(seen) < 10 and len(r.m.tx[1]) >= sum(
                371 if k % 2 == 0 else 76 for k in range(len(seen) + 1)
            ):
                seen.append((j + 1) / 2 - 20 * len(seen))
        r.advance(60)
        check(r.m.tx[1], 10)
        assert (
            cat and len(delays) == 5 and sum(r.protection_history()["interrupts"]) == 10
        ), (i, cat, delays, r.mode)
        assert all(queue(m, ch)[2] == 0 for m, ch in ((r.m, 1), (r.p, 0), (r.p, 1)))
        load = d.accepted - begin
        assert load > 0 and not r.m.dispatch.watchdog
        # Preempt an actual in-flight auto-write at the C pump entry.
        r.lcd_dark(not r.dark)
        for _ in range(550):
            r.step()
            if d.auto:
                break
        assert d.auto, (i, r.get(252), r.mode)
        r.m.dispatch.at(symbols()["lcd_pump"], lambda: pulse(r, 3))
        start = r.time
        r.step()
        assert r.get(115) == 3 and not r.info()["PA"], (i, r.mode, r.get(115))
        for _ in range(24):
            r.step()
            if r.get(254) == 3:
                break
        warn = r.time - start
        assert r.get(254) == 3 and d.reg[64] == 6144, (i, warn, r.mode, r.get(252))
        assert r.mode == "FAULT"
        irq_count = sum(r.protection_history()["interrupts"])
        assert irq_count == 12 and len(seen) == 10 and not any(r.info()["watchdog"])
        pages.append(match("alarm", 210))
        assert (
            not d.early and not b.overrun and not b.visible_writes and not r.pages.trace
        )
        return dict(
            id=i,
            file=catalog()[i]["name"],
            screens=checks,
            retune_ms=retune,
            invert_ms=flip,
            paths="".join(map(str, pages)),
            flips=b.flips,
            bitmap_bytes=b.graph_bytes,
            glyph_bytes=b.font_bytes,
            bus_under_load=load,
            key_max_ms=max(delays),
            cat_pair_ms=cat,
            complete_replies_200ms=len(seen),
            irq_captured=irq_count,
            alert_ms=warn,
            peak_pump_instructions=b.peak,
            over_budget=r.m.dispatch.stats["over_budget"],
            result="PASS",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(trial(7))
    else:
        with ProcessPoolExecutor(5) as pool, open(sys.argv[1], "w", newline="") as f:
            w = None
            for row in pool.map(trial, range(37)):
                if not w:
                    w = csv.DictWriter(f, fieldnames=list(row))
                    w.writeheader()
                w.writerow(row)
                f.flush()
