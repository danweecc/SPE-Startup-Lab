"""Run each compiled WATCH reset in isolation, without Unified or a peer."""
import csv
import sys
from unittest.mock import patch

from settings import SIZE, guest
from strict_peer import create_peer
from guest import Guest
from lab import IO
from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MEM_READ


def probe(i, fill):
    original = Guest.execute
    accesses = [set(), set()]
    hooks = []

    def boot(c, budget):
        private = accesses[c.peer]

        def record(u, op, addr, size, value, data):
            private.add(("r" if op == UC_MEM_READ else "w", (addr-IO-0x70000)//4))

        c.u.mem_write(0, bytes([fill])*32768)
        for k in (0x5040, 0x5240, 0x5830, 0x9020, 0x7010, 0x7050):
            c.c.put(IO+k, fill)
        hooks.append((c, c.u.hook_add(UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE,
                                       record, begin=IO+0x70000, end=IO+0x70fff)))
        result = original(c, budget)
        assert not private, (i, fill, c.peer, private)
        assert c.reset_entry == 0xbfc00000 and c.cp[11,0] == 18000
        assert not c.report()["permit"] and not c.report()["fault"]
        return result

    with patch.object(Guest, "execute", boot):
        m = guest(i, b"\xff"*SIZE, strict=True)
        p = create_peer(i, seed=1234)
    assert m.lines[5]&2 and p.lines[1]&0xc000 == 0xc000
    assert m.c.get(0xa4) == p.c.get(0xa4) == 0
    for start, length in ((0x3000,4096),(0x4400,6656),(0x7000,4096)):
        assert not any(m.u.mem_read(start,length))
    for k, expected in ((0x5040,18),(0x5240,46),(0x5830,4),(0x5800,0x8520),
                        (0x9020,0x1f02),(0x7010,0x2d3),(0x7050,1)):
        assert m.c.get(IO+k) == expected, (i,k,m.c.get(IO+k))
    for cpu, (chip, hook) in enumerate(hooks):
        chip.step(18000)
        chip.u.hook_del(hook)
        reads, writes = [sorted(n for op,n in accesses[cpu] if op==key) for key in "rw"]
        assert bool(reads) == (cpu==0) and not chip.report()["permit"]
        yield [i, cpu+1, fill, 0, len(reads), len(writes),
               " ".join(map(str,reads)), " ".join(map(str,writes))]


if __name__ == "__main__":
    from build import ELFFile, image_file
    with image_file("2strictwatch").open("rb") as f:
        assert not ELFFile(f).get_section_by_name(".symtab").get_symbol_by_name("sim_read")
    with open(sys.argv[1], "w", newline="") as file:
        out = csv.writer(file, lineterminator="\n")
        out.writerow("profile cpu fill reset_accesses first_reads first_writes read_slots write_slots".split())
        for i in range(37):
            for fill in (0x55,0xaa,0xff):
                out.writerows(probe(i,fill))
