"""Run the compiled keypad routine in isolation using the strict guest pins."""

import unittest

from build import ELFFile, image_file
from settings import defaults, guest
from unicorn.mips_const import UC_MIPS_REG_RA, UC_MIPS_REG_V0


class Panel(unittest.TestCase):
    def test_scan(self):
        with image_file("1watch").open("rb") as f:
            addr = (
                ELFFile(f)
                .get_section_by_name(".symtab")
                .get_symbol_by_name("keypad")[0]["st_value"]
            )
        m = guest(7, defaults(7), strict=True)
        tick = 0

        def scan(keys, duration=18):
            nonlocal tick
            m.panel_contacts = keys
            hits = []
            for _ in range(duration):
                tick += 1
                m.c.put(0x100, tick)
                m.u.reg_write(UC_MIPS_REG_RA, 0x9D070000)
                m.u.emu_start(addr, 0x9D070000, count=1000)
                code = m.u.reg_read(UC_MIPS_REG_V0)
                if code:
                    hits.append(code)
            return hits

        self.assertEqual(scan([]), [])
        for j, k in enumerate(
            (1, 2, 3, 4, 0, 5, 6, 7, 8, 9, 10, 0, 11, 12, 13, 14, 15, 16, 0, 17)
        ):
            self.assertEqual(scan([divmod(j, 5)]), [k] if k else [])
            self.assertEqual(scan([]), [])
        self.assertEqual(scan([(1, 2), (2, 3)]), [])
        self.assertEqual(scan([(2, 3)]), [])
        self.assertEqual(scan([]), [])
        self.assertEqual(scan([(3, 4)], 1), [])
        self.assertEqual(scan([]), [])
