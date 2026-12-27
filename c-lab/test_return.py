from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from unified import Unified, new_workspace
from lcd_layout import FONT
from stock_copy import stock_copy
from durable_loader import session


class ReturnTests(unittest.TestCase):
    def setUp(self):
        td = TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.src = Path(td.name) / "lab"
        self.dst = self.src.with_name("stock")

    def test_footer(self):
        for i in (7, 24):
            p = self.src.with_name(str(i))
            new_workspace(p, i)
            r = Unified(p, True)
            r.features_on(1)
            r.frequency(14050)
            r.advance(200)
            r.put(111, 6)
            r.advance(180)
            self.assertTrue(r.get(116))
            expected = bytearray(30 * 12)
            for x, s in [
                (5, "RX TUNE: SAVE" if i == 24 else "PTT + TUNE: SAVE"),
                (132, "RX DISPLAY: UNDO"),
            ]:
                for j, ch in enumerate(s):
                    for y in range(7):
                        row = FONT[8 * (ord(ch) - 32) + y]
                        for bit in range(6):
                            px = x + 6 * j + bit
                            if row & (32 >> bit):
                                expected[(y + 2) * 30 + px // 8] |= 128 >> (px % 8)
            self.assertEqual(r.display_bitmap()[52 * 30 :], bytes(expected))

            pixels = r.display_bitmap()
            r.lcd_dark(True)
            r.advance(180)
            self.assertEqual(r.display_bitmap(), bytes(x ^ 255 for x in pixels))
            r.lcd_dark(False)
            r.advance(180)
            self.assertEqual(r.display_bitmap(), pixels)
            self.assertFalse(r.pages.trace)

    def test_inspection_profiles(self):
        from dashboard import request
        from types import SimpleNamespace
        from unified import transaction

        for i in range(37):
            p = self.src.with_name(str(i))
            new_workspace(p, i)
            pair = SimpleNamespace(snapshot=transaction(p), get=lambda k: 0, info=None)
            for section in ("ant", "atu", "cal", "pc"):
                rows = request(
                    pair,
                    None,
                    dict(action="inspect", section=section, ant=1, generation=0),
                )
                self.assertEqual(bool(rows), not (section == "pc" and i == 24))
            self.assertEqual(transaction(p), pair.snapshot)

    def test_compatible_protection(self):
        from stock_copy import internal_clone
        from settings_store import update
        from page_bus import RESERVE

        new_workspace(self.src, 7)
        lab = self.src.with_name("internal")
        internal_clone(self.src, lab)
        data = bytearray(update(lab)[2])
        for k in (0x805F, 0x8200, 0x9FFF, 0x20000):
            data[k] ^= 1
        update(lab, lambda *args: (bytes(data), []))
        stock_copy(lab, self.dst, True)
        self.assertEqual(update(self.dst)[2], update(self.src)[2])
        data[RESERVE.start] ^= 1
        with self.assertRaisesRegex(ValueError, "reserved"):
            update(lab, lambda *args: (bytes(data), []))

    def test_guard(self):
        new_workspace(self.src, 7)
        with self.assertRaises(FileExistsError):
            stock_copy(self.src, self.src)
        with session(self.src) as db:
            db.execute("CREATE TABLE physical_pages(address INTEGER)")
            db.execute("INSERT INTO physical_pages VALUES(64)")
        with self.assertRaisesRegex(ValueError, "pending journal"):
            stock_copy(self.src, self.dst)
        self.assertFalse(self.dst.exists())
        with session(self.src) as db:
            db.execute("DELETE FROM physical_pages")
            db.execute("UPDATE watch SET checksum=NULL")
        with self.assertRaisesRegex(ValueError, "checksum"):
            stock_copy(self.src, self.dst)
        self.assertFalse(self.dst.exists())
