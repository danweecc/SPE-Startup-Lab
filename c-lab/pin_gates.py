"""Classify stock RA15 preconditions and join to measured timer events."""
import csv,sys
from pathlib import Path
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32
from core_matrix import jobs


def gate(a,pc):
    ins=[]
    for op in Cs(CS_ARCH_MIPS,CS_MODE_MIPS32).disasm(a[pc:pc+64],pc):
        ins.append(op)
        if op.mnemonic=="sh":
            break
    assert [x.mnemonic for x in ins[:3]]==["lw","andi","bnez"]
    assert ins[1].op_str.endswith(", 0x8000") and ins[-1].mnemonic=="sh"
    values={}
    tests=[]
    for j,x in enumerate(ins):
        args=x.op_str.split(", ")
        if x.mnemonic=="lhu":
            assert args[1].endswith("($gp)")
            values[args[0]]=hex(0x8170+int(args[1].split("(")[0],0))
        if x.mnemonic in ("sltu","sltiu"):
            branch=ins[j+1]
            assert branch.mnemonic=="bnez" and branch.op_str.split(", ")[0]==args[0]
            rhs=values[args[2]] if x.mnemonic=="sltu" else str(int(args[2],0))
            tests.append(values[args[1]]+" >= "+rhs)
    return " and ".join(tests) or "pin alone"


def run(library,measurements,out):
    with measurements.open() as f:
        data={(r["build"],r["pin"],r["case"]):r for r in csv.DictReader(f)}
    with out.open("w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("profile build drive_ticks drive_gap drive_fault_ms drive_rf1_ms swr_gate swr_pin_rf1_ms swr_forward_rf1_ms swr_combined_arm_ms swr_ticks swr_combined_rf1_ms".split())
        for i,n,a,_ in jobs(library):
            def case(pin,k):
                return data[n,str(pin),k]
            d=case(14,"hold")
            s=case(15,"combined")
            test=gate(a,int(s["read_sites"].split()[0],0))
            assert not case(14,"brief")["rf1_ms"]
            assert int(d["peak_40"])==float(d["fault_ms"])-float(d["armed_ms"])
            ticks=float(s["fault_ms"])-float(s["armed_ms"])
            w.writerow([i,n,d["peak_40"],case(14,"brief")["clear_41"],d["fault_ms"],d["rf1_ms"],
                        test,case(15,"hold")["rf1_ms"],case(15,"forward")["rf1_ms"],s["armed_ms"],ticks,s["rf1_ms"]])


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
