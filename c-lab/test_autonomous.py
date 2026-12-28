"""Build AUTO and PAGE_TEST before running these offline tests."""
import struct
import unittest

from autonomous import Pair,trial
from autonomous_faults import check
from build import ELFFile,image_file
from continuous import PC
from unicorn.mips_const import UC_MIPS_REG_S0


class Autonomous(unittest.TestCase):
    def test_no_private_symbols(self):
        for role in ("1auto","2auto","1page"):
            with image_file(role).open("rb") as f:
                table=ELFFile(f).get_section_by_name(".symtab")
                for name in ("sim_read","sim_out"):
                    self.assertFalse(table.get_symbol_by_name(name))

    def test_negative_controls(self):
        # Deliberately run a two-instruction probe in unused guest memory,
        # separate from the unmodified integrated trials.
        for write in (False, True):
            pair=Pair(7)
            for cpu in (pair.m,pair.p):
                op=0xad000000 if write else 0x8d090000
                cpu.u.mem_write(0x4000,struct.pack("<II",0x3c08bf87,op))
                with self.assertRaisesRegex(RuntimeError,"private I/O"):
                    cpu.u.emu_start(0xa0004000,0xa0004008,count=2)

    def test_coalesced(self):
        r=Pair(7)
        for cpu in (r.m,r.p):
            cpu.dispatch.stalled=True
            for _ in range(4):
                cpu.step(18000)
            self.assertEqual(cpu.irqs[0],4)
            self.assertEqual(cpu.wdt_feeds,0)
            cpu.dispatch.stalled=False
            cpu.step(1)
            self.assertEqual(cpu.u.reg_read(UC_MIPS_REG_S0),4)
            self.assertEqual(cpu.wdt_feeds,1)
            self.assertEqual(cpu.u.reg_read(PC),0x9d001100)
            cpu.step(1)
            self.assertEqual(cpu.wdt_feeds,1)

    def test_keying(self):
        trial(7)
        trial(7,2)

    def test_storage_and_faults(self):
        check(7)
