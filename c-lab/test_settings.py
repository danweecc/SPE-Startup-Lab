"""Offline replacement CPU1 persistence and preservation tests."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from settings import (
    RATES,
    build,
    cat,
    catalog,
    choices,
    create,
    defaults,
    edit_image,
    guest,
    layout,
    transaction,
)

from settings_store import checkpoint


def setUpModule():
    build(watch=True)


class SavedSettings(unittest.TestCase):
    def test_all_choices(self):
        from front_panel import inspect

        tested = 0
        for i in range(len(catalog())):
            base = defaults(i)
            for row in choices(i):
                req = {k: row[k] for k in ("radio", "model", "option")}
                if row["baud_index_offset"]:
                    req["baud"] = RATES[-1]
                if int(row["civ_max"]):
                    req["civ"] = int(row["civ_max"])
                data, _ = edit_image(i, base, {"cat1": req, "cat2": req})
                for side in (1, 2):
                    result = cat(i, data, side)
                    self.assertFalse(result["warnings"], (i, row, result))
                    for key in ("radio", "model", "option"):
                        self.assertEqual(
                            result[key], req[key] or None, (i, row, result)
                        )
                    if "baud" in req:
                        self.assertEqual(result["baud"], req["baud"])
                    if "civ" in req:
                        self.assertEqual(result["civ"], f"{req['civ']:02X}h")
                self.assertFalse(inspect(guest(i, data), (i, 0, data, [])), (i, row))
                tested += 1
        self.assertEqual(tested, 994)

    def test_persistence(self):
        for i in range(len(catalog())):
            with tempfile.TemporaryDirectory() as tmp:
                db = Path(tmp) / "test.sqlite"
                sentinels = bytearray(bytes(range(256)) * 1024)
                # Keep non-settings sentinels, with a valid non-duplicated starting grid.
                grid = 0x8001 if i == 24 else 0x8100
                end = grid + 4 * (layout(i) >> 8 & 255)
                sentinels[grid:end] = defaults(i)[grid:end]
                source = bytes(sentinels)
                create(db, i, source)
                bands = layout(i) >> 8 & 255
                scope = "B" if bands == 12 else "IN2"
                prefs = {"beep": True, "start_bit": True, "temperature_bit": True}
                if bands == 12:
                    prefs.update(bank="B")
                    if i != 11:
                        prefs.update(fan_bit=True)
                patch = {
                    "cat1": {"radio": "ICOM", "baud": 19200},
                    "cat2": {"radio": "ICOM", "baud": 38400},
                    "set": prefs,
                    "antennas": [
                        {
                            "scope": scope,
                            "index": bands - 1,
                            "slot": 2 if bands == 12 else 3,
                            "port": 4,
                        }
                    ],
                }
                if layout(i) & 255:
                    patch["cat1"]["civ"] = 75
                    patch["cat2"]["civ"] = "DISABLED"
                _, _, preview, writes = transaction(db, patch, True)
                self.assertTrue(writes)
                self.assertEqual(transaction(db)[2], source)
                self.assertEqual(transaction(db, patch)[1:3], (1, preview))
                self.assertEqual(transaction(db)[2], preview)
                self.assertEqual(transaction(db, patch)[1:], (1, preview, []))
                # Independent sentinels cover the entire ATU region and the
                # gap containing calibration, flags and factory selectors.
                self.assertEqual(preview[0x8130:], source[0x8130:])
                self.assertEqual(preview[0x805F:0x80E4], source[0x805F:0x80E4])
                self.assertEqual(preview[0x80E6:0x8100], source[0x80E6:0x8100])
                self.assertEqual(preview[45:0x8001], source[45:0x8001])
                self.assertEqual(preview[1], 47 if bands == 12 and i != 11 else 15)
                self.assertEqual(cat(i, preview, 1)["baud"], 19200)
                self.assertEqual(cat(i, preview, 2)["baud"], 38400)
                with self.assertRaises(ValueError):
                    checkpoint(db, i, 0, source)
                with self.assertRaises(ValueError):
                    transaction(db, {"cat1": {"baud": 1200}, "set": {"invalid": True}})
                self.assertEqual(transaction(db)[2], preview)

    def test_bypass(self):
        for i, scope in [(7, "A"), (24, "IN1"), (4, "IN1")]:
            e = defaults(i)
            patch = {
                "antennas": [
                    {"scope": scope, "index": 0, "slot": 2, "port": 6, "bypass": True}
                ]
            }
            if i == 7:
                with self.assertRaises(ValueError):
                    edit_image(i, e, patch)
                patch["policy"] = {"A": {"mode": "REMOTE"}}
            out, _ = edit_image(i, e, patch)
            addr = 0x8001 if i == 24 else 0x8100
            self.assertEqual(out[addr], 0xE1)
            patch["antennas"][0]["bypass"] = False
            out, _ = edit_image(i, out, patch)
            self.assertEqual(out[addr], 0x61)

    def test_stale_and_original(self):
        from settings_store import update

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "store.sqlite"
            original = defaults(7)
            create(path, 7, original)
            first = transaction(path)[:3]
            for v in [True, False, True]:
                transaction(path, {"set": {"beep": v}})
            self.assertEqual(update(path, original=True)[:3], first)
            with self.assertRaises(ValueError):
                transaction(path, {"set": {"beep": False}}, expected=first)
            with sqlite3.connect(path) as db:
                db.execute("UPDATE watch SET image=zeroblob(262144) WHERE generation=3")
            db.close()
            with self.assertRaises(ValueError):
                transaction(path)
            self.assertEqual(update(path, original=True)[2], original)

    def test_editor(self):
        from unittest.mock import patch

        from settings_gui import Editor, messagebox, tk

        with tempfile.TemporaryDirectory() as tmp:
            for i in (7, 24, 29):
                path = Path(tmp) / str(i)
                create(path, i, defaults(i))
                root = tk.Tk()
                root.withdraw()
                gui = Editor(root, path)
                gui.radios[0][3].set("38400")
                gui.fields[0][0].set("1")
                gui.fields[-1][0].set("4*")
                with (
                    patch.object(messagebox, "askokcancel", side_effect=[False, True]),
                    patch.object(messagebox, "showerror", side_effect=AssertionError),
                ):
                    gui.preview()
                    self.assertEqual(transaction(path)[1], 0)
                    gui.preview()
                _, n, data, _ = transaction(path)
                self.assertEqual(n, 1)
                self.assertEqual(cat(i, data, 1)["baud"], 38400)
                self.assertTrue(data[1] & 2)
                self.assertEqual(
                    data[0x8028] & 15 if i == 24 else data[0x812E] >> 4, 12
                )

    def test_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "test.sqlite"
            original = defaults(7)
            create(db, 7, original)
            with self.assertRaises(FileExistsError):
                create(db, 7, original)
            for p in (
                {"cat2": {"civ": 176}},
                {"cat2": {"baud": 9601}},
                {"cat1": {"radio": "YAESU"}},
                {"set": {"beep": 2}},
                {"antennas": [{"scope": "A", "index": 12, "slot": 1, "port": 1}]},
            ):
                with self.assertRaises(ValueError):
                    transaction(db, p)
            self.assertEqual(transaction(db)[2], original)
            with sqlite3.connect(db) as conn:
                conn.execute("UPDATE watch SET image=zeroblob(262144)")
            conn.close()
            with self.assertRaises(ValueError):
                transaction(db)
        with self.assertRaises(ValueError):
            edit_image(29, defaults(29), {"cat1": {"civ": "DISABLED"}})
        with self.assertRaises(ValueError):
            edit_image(24, defaults(24), {"set": {"bank": "B"}})
