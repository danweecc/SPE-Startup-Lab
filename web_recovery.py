"""Bounded reset probes of a disposable flash pair, with no hardware transport."""
from hashlib import sha256
from unicorn import Uc, UcError, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_PROT_READ, UC_PROT_EXEC
from unicorn.mips_const import UC_MIPS_REG_PC
from flash import PF,PAGE

def probe(buf):
    """Start at the application's entry offset, with blank RAM and passive SFR memory."""
    u=Uc(UC_ARCH_MIPS,UC_MODE_MIPS32)
    u.mem_map(0,65536)
    u.mem_map(0x1f800000,0x100000)
    u.mem_map(PF,len(buf))
    u.mem_write(PF,buf)
    u.mem_protect(PF,len(buf),UC_PROT_READ|UC_PROT_EXEC)
    entry=0x9d001000
    result='instruction limit'
    try:
        u.emu_start(entry,0,count=4096)
    except UcError as exc:
        result=str(exc)
    if buf[PAGE:PAGE+4]==b'\xff'*4:
        result='erased application entry'
    return dict(pc=hex(u.reg_read(UC_MIPS_REG_PC)),result=result)


class Interrupted:
    def __init__(self,pair,targets,slots):
        self.banks=tuple(bytes(c.pf) for c in pair.chips)
        self.targets=targets
        self.slots=slots.copy()
        self.cycles=0

    def cycle(self):
        self.cycles+=1
        chips=[]
        for bank,target in zip(self.banks,self.targets):
            dirty=[j//PAGE for j in range(0,len(target),PAGE) if bank[j:j+PAGE]!=target[j:j+PAGE]]
            chips.append(dict(mismatch=dirty,sha=sha256(bank).hexdigest(),**probe(bank)))
        return dict(cycles=self.cycles,chips=chips)
