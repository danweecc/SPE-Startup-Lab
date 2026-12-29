"""Optional web AUTO acceleration using the pinned stock native hooks."""
from contextvars import ContextVar
import os
import sys
from matrix import CPU
from continuous import PC

# Leave non-web runs, instruction profiling and injection tests on the
# reference implementation. No changes to guest clocks or device cadence.
web_pair=ContextVar("web_pair",default=False)

def acceleration(buf,auto):
    mode=os.environ.get("SPE_AUTO_IO","native")
    if not auto or not web_pair.get() or mode=="python" or sys.byteorder!="little":
        return CPU(buf,None),False
    from fast_blocks import MappedCPU,library
    cpu=MappedCPU(buf,None)
    cpu.auto_adc=True
    if mode=="native" and os.environ.get("SPE_FAST")=="native":
        try:
            library()
        except (OSError,RuntimeError):
            pass
        else:
            return cpu,True
    return cpu,False

def register_hook(m,c):
    """Stay on the mapped page for simple digital inputs and flag clears."""
    from unicorn import UC_MEM_READ
    words=c.words
    slow=m.io
    def io(u,op,a,size,value,data):
        k=a-0x1f800000
        if size==4 and m.domain is None and not m.timing:
            if op==UC_MEM_READ and k in (0x86010,0x86150,0x860d0):
                words[k>>2]=m.pins((k-0x86010)>>6)
                return
            if op!=UC_MEM_READ and k in (0x81034,0x81044):
                words[(k-4)>>2]&=~value
                return
        return slow(u,op,a,size,value,data)
    return io

def execute(m,budget):
    u=m.u
    tracker=getattr(u,"_spe_tracker",None)
    if tracker is None:
        from fast_blocks import attach
        tracker=attach(u)
        u.ctl_flush_tb()
    tracker.limit=tracker.remaining=budget
    shadow=u._spe_shadow
    cp=m.cp
    shadow.cp[:]=cp[12,0],cp[13,0],cp[14,0]
    shadow.active=1
    shadow.returned=0
    try:
        u.emu_start(u.reg_read(PC),0)
    finally:
        shadow.active=0
        cp[12,0],cp[13,0],cp[14,0]=shadow.cp
        m.returned=bool(shadow.returned)
    if shadow.error or tracker.outside or tracker.remaining<0:
        raise RuntimeError("AUTO register, execution range or instruction budget fault")
