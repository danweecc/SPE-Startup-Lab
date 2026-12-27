"""Check Unified interlocks, local persistence and interrupted recovery offline."""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import json, sys
from unified import Unified, new_workspace, catalog, transaction, create
from virtual_pa import VirtualPA
from page_bus import boot
from cat_compare import response


def check(i):
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "storage"
        new_workspace(path, i)
        r = Unified(path, True)
        r.frequency(14050)
        r.advance(160)
        assert r.mode == "STANDBY" and not r.get(149), (i, r.mode, r.get(149))
        row = dict(profile=i, build=catalog()[i]["name"])
        initial = r.snapshot[2]

        def wait_save(label):
            for _ in range(3800):
                r.step()
                if r.get(137) == 1:
                    break
            else:
                raise AssertionError((i, label, r.mode, r.notice, r.m.screen()))
            start = r.time
            n = r.snapshot[1]
            for _ in range(1500):
                r.step()
                if not r.get(137):
                    break
            assert r.snapshot[1] == n + 1 and r.notice == label, (
                i,
                label,
                r.notice,
                r.mode,
            )
            assert r.pages.stats["target"] and r.pages.stats["ack"]
            return r.time - start

        r.put(111, 9)
        row["auto_ms"] = wait_save("ATU saved")
        r.advance(100)
        r.put(111, 6)
        r.advance(100)
        if i != 24:
            r.p.port[5] = 0
            r.advance(15)
        r.put(111, 9)
        row["manual_ms"] = wait_save("Manual match saved")
        r.p.port[5] = 4096
        r.advance(120)
        assert r.snapshot[2][:65536] == initial[:65536]
        assert r.snapshot[2][131072:] == initial[131072:]
        patch = {"set": {"fan": 1}} if i != 11 else {"cat1": {"baud": 19200}}
        target = transaction(path, patch, True)[2]
        assert target != r.snapshot[2]
        start = r.time
        r.persist(target)
        row["config_ms"] = r.time - start - 35
        r.advance(120)
        assert transaction(path)[2] == target
        scope = "IN1" if row["build"].endswith("pk1") else "A"
        selected = transaction(
            path, {"selected": [dict(scope=scope, index=0, slot=2)]}, True
        )[2]
        assert selected != target
        start = r.time
        r.persist(selected)
        row["selection_ms"] = r.time - start - 35
        assert transaction(path)[2] == selected
        target = selected
        r.advance(110)
        r.pa = VirtualPA(row["build"], 25, 0.5, 25)
        r.p.port[5] = 0
        r.advance(80)
        assert r.mode == "STANDBY_TX" and r.pa.output["through_w"] == 25
        ant = r.m.report()["antenna"]
        coils = r.contacts.network
        r.put(111, 4)
        r.advance(30)
        assert r.m.report()["antenna"] == ant and r.mode == "STANDBY_TX"
        r.frequency(7100)
        for _ in range(230):
            r.step()
            assert not r.pa.output["bias"] and not r.pa.output["watts"]
            assert r.contacts.network == coils and r.m.report()["antenna"] == ant, (
                i,
                r.mode,
                coils,
                r.contacts.network,
            )
        assert r.mode == "HOLD", (i, r.mode)
        r.p.port[5] = 4096
        r.advance(180)
        assert r.mode == "STANDBY" and r.get(108) == 7100
        r.pa = None
        r.frequency(0)
        r.p.rx[1].extend(response("ICOM", 14050))
        r.advance(150)
        assert r.get(108) == 14050, (i, r.get(108))
        r.advance(1160)
        assert not r.get(108) and r.mode == "HOLD", (i, r.get(108), r.mode)
        row["cat_loss"] = r.mode
        r.frequency(14050)
        r.advance(150)
        assert r.mode == "STANDBY"
        r.stage_local(initial, "SAVED")
        for _ in range(2000):
            r.step()
            if r.pages.pending and r.pages.pending[1] < 262144:
                break
        else:
            raise AssertionError((i, r.notice, r.mode))
        r.pages.cut(63)

        def rf(m, bus, tick):
            if tick >= 4:
                m.adc[2] = 111
            assert not m.c.get(0x118)

        try:
            boot(path, transaction(path), stimulus=rf)
        except RuntimeError as e:
            assert "inhibited" in str(e)
        else:
            raise AssertionError("RF missed")
        r.m.adc[2] = 111
        try:
            r.reset("brownout")
        except RuntimeError as e:
            assert "inhibited" in str(e)
        else:
            raise AssertionError("RF at reset missed")
        r.advance(20)
        assert r.mode == "FAULT" and r.get(149) == 16
        fresh = Unified(path, True)
        assert fresh.snapshot[2] == target and bytes(fresh.m.ee) == target
        row["rf_recovery"] = "inhibited then rolled back"
        fresh.frequency(14050)
        fresh.advance(150)
        for key in [14, 17, 16, 17, 17]:
            fresh.put(111, key)
            fresh.advance(10)
        assert fresh.get(137) == 1 and transaction(path)[2] == target, (
            i,
            fresh.mode,
            fresh.notice,
        )
        fresh.advance(180)
        assert (
            fresh.notice == "SAVED"
            and fresh.pages.stats["target"]
            and transaction(path)[2] != target
        )
        row["panel_pages"] = fresh.pages.stats["target"]
        bad = bytearray(initial)
        bad[179 if row["build"].endswith("pk1") else 156] = 0
        other = Path(tmp) / "bad"
        create(other, i, bytes(bad))
        bad = Unified(other, True)
        assert bad.mode == "FAULT" and bad.get(149) & 1
        row["unknown_id"] = bad.mode
        invalid = bytearray(initial)
        invalid[0x8001 if i == 24 else 0x8100] = 0x11
        other = Path(tmp) / "invalid"
        create(other, i, bytes(invalid))
        wrong = Unified(other, True)
        wrong.frequency(14050)
        wrong.advance(150)
        assert wrong.get(149) & 2 and not wrong.get(60) and not wrong.m.c.get(0x118), (
            i,
            wrong.get(149),
            wrong.get(56),
        )
        row["config_fault"] = wrong.get(56)
        return row


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        tasks = [
            pool.submit(check, i)
            for i in (map(int, sys.argv[1:]) if sys.argv[1:] else range(37))
        ]
        for t in tasks:
            try:
                print(json.dumps(t.result()), flush=True)
            except Exception as exc:
                print(repr(exc), file=sys.stderr, flush=True)
        for t in tasks:
            t.result()
