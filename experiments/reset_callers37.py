"""Verify the static chain to RSWRST in each paired application."""
import csv
import struct
import sys
from pathlib import Path

from core_matrix import jobs
from fw import dis
from migration_handoff import CPU, run, UC_MIPS_REG_GP


def trace(job, boot):
    _, name, a, b = job
    x, y = (int(row["direct"].split("/")[0], 16) for row in boot
            if row["build"] == name and row["RCON"] == "0x1")
    cpu = dis(a)
    peer = dis(b)
    send, = (k for k,v in cpu.items() if v.endswith(", 0xd718") and x-400 < k < x)
    assert cpu[send+4] == "jal 0xd001970" and cpu[send+8].endswith(", 0x4954")
    entry = send-96
    assert cpu[entry].startswith("lbu ") and cpu[entry+32].endswith(", 0x66")
    assert cpu[send-40].endswith(", "+hex(send))
    caller, = (k for k,v in cpu.items() if v in ("jal "+hex(0xd000000+entry), "j "+hex(0xd000000+entry)))
    branch = max(k for k,v in cpu.items() if k < caller and v.startswith("jr "))
    assert cpu[branch-20].startswith("lui ") and cpu[branch-12].startswith("addiu ")
    base = ((int(cpu[branch-20].split(", ")[-1],0)<<16)
            + int(cpu[branch-12].split(", ")[-1],0) - 0x9d000000)
    bound = next(int(cpu[k].split(", ")[-1],0) for k in range(branch-32,branch-20,4)
                 if cpu[k].startswith("sltiu "))
    screen, = (n for n in range(bound)
               if struct.unpack_from("<I",a,base+n*4)[0] == 0x9d000000+caller)
    receive, = (k for k,v in peer.items() if k < 0x3000 and v.endswith(", 0x4954"))
    queue = next(k for k in range(receive,receive+44,4) if peer[k]=="jal 0xd001818")
    assert peer[queue+4].endswith(", 1")
    pop, = (k for k,v in peer.items() if v=="jal 0xd001884")
    jump = next(k for k in range(pop,pop+100,4) if peer[k].startswith("jr "))
    table = next(int(peer[k].split(", ")[-1],0) for k in range(jump-20,jump,4)
                 if peer[k].startswith("addiu "))
    case = struct.unpack_from("<I",b,table)[0]-0x9d000000
    assert case == jump+8 and case < y < case+160
    assert any(peer[k].endswith(", -1") for k in range(pop,jump,4))
    for code,pc in [(cpu,x),(peer,y)]:
        assert code[pc].startswith("sw ") and any(code[k]=="b "+hex(k) for k in range(pc+8,pc+24,4))
    # Execute the CPU1 branch with its internal selector byte. No serial input.
    for value, target in [(12,send-24), (101,send-24), (102,send)]:
        core = CPU(a,cpu)
        slot = core.u.reg_read(UC_MIPS_REG_GP) + struct.unpack_from("<h",a,entry)[0]
        core.put(slot & 0xffff,value,1)
        core.run(entry,target)
    pages = {base + k//4096: data[k:k+4096]
             for base,data in [(64,b),(0,a)] for k in range(0,len(data),4096)}
    replay = run(job[0],name,pages)
    assert replay[5] == hex(send) and replay[8] == hex(x)
    assert replay[10] == hex(case) and replay[13] == hex(y)
    return [name, screen, replay[6], replay[11], replay[14], replay[15], *(hex(pc) for pc in (caller,entry,send,x,receive,queue,pop,table,case,y))]


if __name__ == "__main__":
    folder = Path(sys.argv[2])
    with (folder/"boot-controls.csv").open() as f:
        boot = list(csv.DictReader(f))
    with (folder/"reset-callers.csv").open("w",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow("build screen wait1 wait2 corrupt_rejected reset_after_error dispatch handler priority cpu1_reset match enqueue pop table case1 cpu2_reset".split())
        for job in jobs(Path(sys.argv[1])):
            try:
                w.writerow(trace(job,boot))
            except Exception:
                print(job[1])
                raise
