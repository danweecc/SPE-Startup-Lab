"""Passive AUTO CPU1 telemetry snapshot for the browser's vector display."""
from struct import Struct

# c-lab/state.h, in enum Field order. Every value has a corresponding validity bit.
FIELDS = ("frequency model faults revision watts swrAtu swrAnt volts amps temperature "
          "cap mode band antenna input bank power atu trips ind mute profile").split()
LAYOUT = Struct('<24I')

def locate(graphics,symbol="state_now",size=LAYOUT.size):
    # The caller has already selected the trusted ELF revision for this CPU.
    from build import ELFFile, image_file
    with image_file('1graphic' if graphics else '1auto').open('rb') as stream:
        table=ELFFile(stream).get_section_by_name('.symtab')
        symbols=table.get_symbol_by_name(symbol) if table else None
        if not symbols or symbols[0]['st_size']!=size:
            return None
        return symbols[0]['st_value'] & 0x1fffffff

def snapshot(rig):
    address=getattr(rig,'operating_address',None)
    if address is None:
        return None
    values=LAYOUT.unpack(rig.m.u.mem_read(address,LAYOUT.size))
    valid,ms=values[-2:]
    if not ms or not valid or valid>>len(FIELDS):
        return None
    fields={name:values[i] if valid&(1<<i) else None for i,name in enumerate(FIELDS)}
    page=getattr(rig,'page_address',None)
    if page is not None:fields['page']=int.from_bytes(rig.m.u.mem_read(page,4),'little')
    addr=getattr(rig,'derate_address',None)
    if addr is not None:
        fields['derate']=int.from_bytes(rig.m.u.mem_read(addr,4),'little')
    fields['ms']=ms
    fields['monitor']=getattr(rig,'replacement',None)==1
    return fields
