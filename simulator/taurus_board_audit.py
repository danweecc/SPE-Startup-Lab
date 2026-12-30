"""Compare June 2026 stock Taurus applications in Startup Lab. Offline only."""
import csv
import hashlib
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "c-lab"))
from flash import catalog, load, digest
from rx28 import configured
from init_matrix import Trace, REG, IO, PC
from unicorn import UC_HOOK_MEM_READ

OUT = ROOT / "hardware" / "taurus-study"


def save(name, header, rows):
    OUT.mkdir(exist_ok=True)
    with (OUT / (name + ".csv")).open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header.split())
        writer.writerows(rows)


def job(i):
    a = catalog()[i]
    path = next((ROOT / "firmware").rglob(a["name"]))
    assert digest(path.read_bytes()) == a["sha256"]
    return i, a["name"], *load(path)


class Startup(Trace):
    def __init__(self, c):
        self.stream = hashlib.sha256()
        self.n = 0
        self.order = []
        self.port = Counter()
        self.gpio = Counter()
        super().__init__(c)
        c.u.hook_add(UC_HOOK_MEM_READ, self.read, begin=IO+0x86000, end=IO+0x861bf)

    def read(self, u, op, a, size, value, data):
        if (a-IO) % 64 in range(16, 20):
            self.port[chr(65+(a-IO-0x86000)//64), hex(u.reg_read(PC)), size] += 1

    def write(self, u, op, a, size, v, data):
        if 0x86000 <= a-IO < 0x861c0 and 16 <= (a-IO)%64 < 48:
            self.gpio[hex(a-IO),hex(u.reg_read(PC)),size,hex(v)] += 1
        if ((a-IO) & ~15) in REG:
            self.stream.update(f"{a},{size},{v};".encode())
            self.n += 1
            self.order.append((a-IO,size,v))
        super().write(u, op, a, size, v, data)


def run(task):
    i, code = task
    j = job(i)
    r = configured(j, cat=True, tuner=True, identity=code)
    before = bytes(r.m.ee)
    traces = [Startup(c) for c in (r.m, r.p)]
    r.advance(3000)
    screen = " ".join(" ".join(r.m.screen()).replace("~"," ").split())
    print(i, code, screen[:55], flush=True)
    changes = [k for k,(x,y) in enumerate(zip(before,r.m.ee)) if x!=y]
    state = [i,code, r.m.c.get(972)&255, r.m.ee[156], len(changes), " ".join(hex(k) for k in changes), screen]
    regs, streams, ports, gpio = [], [], [], []
    for cpu, t in enumerate(traces, 1):
        key = [i,code,cpu]
        streams.append(key+[t.n,t.stream.hexdigest(), t.keys, hex(t.c.cp[15,1])])
        for a,(m,v) in sorted(t.reg.items()):
            if REG[a] != "SYSKEY":
                regs.append(key+[REG[a],hex(a),hex(m),hex(v)])
        for (bank,pc,size),count in sorted(t.port.items()):
            ports.append(key+[bank,pc,size,count])
        for key2,count in sorted(t.gpio.items()):
            gpio.append(key + list(key2) + [count])
    return [state], regs, streams, ports, gpio, [t.order for t in traces] if "Standby" in screen else []


def compare_boot():
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(4) as pool:
        data = list(pool.map(run, [(i,c) for i in (6,25) for c in (61,62,100,255)]))
    for k,(name,fields) in enumerate([
        ("identity","series_byte identity_after net_bytes addresses lcd"),
        ("registers","cpu register offset mask value"),
        ("streams","cpu writes sha256 syskeys ebase"),
        ("ports","cpu bank pc size reads"),
        ("gpio","cpu offset pc size value writes")]):
        save(name, "id identity "+fields, [row for case in data for row in case[k]])

    comparisons, deltas = [], []
    for idx in (1, 6):
        for cpu, (left, right) in enumerate(zip(data[0][5], data[idx][5]), 1):
            assert len(left) == len(right) and left
            differences = [i for i,(a,b) in enumerate(zip(left,right)) if a != b]
            for pos in differences:
                row = [*data[idx][0][0][:2],cpu,pos]
                for k,size,v in (left[pos],right[pos]):
                    row.extend([REG[k & ~15],hex(k),size,hex(v)])
                deltas.append(row)
            def by_register(events):
                groups = {}
                for k, size, value in events:
                    groups.setdefault(REG[k & ~15], []).append((k,size,value))
                return groups
            x,y = by_register(left),by_register(right)
            changed = sorted(k for k in x.keys() | y.keys() if x.get(k)!=y.get(k))
            comparisons.append([*data[idx][0][0][:2],cpu,len(left),len(x),len(differences),
                                differences[0] if differences else "", " ".join(changed)])
    save("interleaving","id identity cpu position left offset1 size1 value1 right offset2 size2 value2",deltas)
    save("comparison","id identity cpu writes registers different_positions first_zero_based changed_register_streams",comparisons)

def compare_code():
    """Direct-call targets partition code into spans, not proven function ends."""
    from fw import dis

    def index(j):
        end = catalog()[j[0]]["images"][0]["end"]
        z = dis(j[2])
        calls = {k: int(s[4:],16)-0xD000000 for k,s in z.items()
                 if k < end and s.startswith("jal ")}
        starts = sorted(set(calls.values()))
        assert 0 <= starts[0] and starts[-1] < end
        rank = {pc:i for i,pc in enumerate(starts)}
        spans = []
        for lo,hi in zip(starts,starts[1:]+[end]):
            body = j[2][lo:hi]
            normalized, targets = [], []
            for pc in range(lo,hi,4):
                if pc in calls:
                    targets.append(rank[calls[pc]])
                    normalized.append(targets[-1])
                else:
                    normalized.append(j[2][pc:pc+4])
            spans.append((lo,body,normalized,targets))
        return spans, [(pc,rank[v]) for pc,v in calls.items()]

    left,right = job(6),job(25)
    assert left[3] == right[3]
    save("images","id cpu bytes sha256",[[j[0],n,len(buf),digest(buf)]
         for j in (left,right) for n,buf in enumerate(j[2:],1)])
    a,x = index(left)
    b,y = index(right)
    assert len(a)==len(b) and len(x)==len(y)
    rows = []
    for i,((p,u,m,c),(q,v,n,d)) in enumerate(zip(a,b)):
        match = "exact" if u==v else "jal_relocated" if m==n else "different"
        rows.append([i,hex(p),hex(q),len(u),len(v),match,len(c),len(d),
                     "same" if c==d else "reordered" if sorted(c)==sorted(d) else "different"])
    save("cpu1-spans","rank pk4 pk5 bytes4 bytes5 match calls4 calls5 targets",rows)
    save("cpu1-calls","pk4 target_rank4 pk5 target_rank5",
         [[hex(p),u,hex(q),v] for (p,u),(q,v) in zip(x,y) if u!=v])
    print(len(x),Counter(r[5] for r in rows), Counter(r[-1] for r in rows))



def check_profiles():
    """Check a shared digital profile with model-specific policy against recorded runs."""
    def rows(name):
        with (OUT / (name+".csv")).open(encoding="utf-8-sig",newline="") as f:
            return list(csv.DictReader(f))

    policy = {6: ({61:1,62:2}, "both levels"), 25: ({100:2}, "low only")}
    cases = rows("identity")
    assert len(cases)==8
    for r in cases:
        i,c = int(r["id"]),int(r["identity"])
        code = policy[i][0].get(c,0)
        assert int(r["series_byte"])==code and int(r["identity_after"])==c
        assert ("Standby" if code else "Wrong Firmware") in r["lcd"]

    def compare(name,keys,weight=None):
        groups = {}
        for r in rows(name):
            pair = (int(r["id"]),int(r["identity"]))
            key = tuple(r[k] for k in keys.split())
            groups.setdefault(pair,Counter())[key] += int(r[weight]) if weight else 1
        assert groups[6,61]==groups[6,62]==groups[25,100],name
        return groups[6,61]

    assert len(compare("registers","cpu register offset mask value"))==121
    compare("gpio","cpu offset size value","writes")
    compare("ports","cpu bank pc size","reads")
    comparisons = rows("comparison")
    assert len(comparisons)==4 and all(not r["changed_register_streams"] for r in comparisons)
    assert all(int(r["different_positions"])==0 for r in comparisons if r["cpu"]=="2")
    sweep = rows("../gpio-activity")
    pads = {}
    for i,(_,expected) in policy.items():
        pads[i] = {(r["cpu"],r["pad"]):r["post_boot"] for r in sweep
                   if r["build"]==catalog()[i]["name"]}
        assert pads[i]["1","RA6"]==expected
    assert pads[6].keys()==pads[25].keys()
    delta = [k for k in pads[6] if pads[6][k]!=pads[25][k]]
    assert delta==[("1","RA6")]
    print("PASS",len(cases),"identity tests and",len(pads[6]),"GPIO activity classifications")


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        check_profiles()
    elif len(sys.argv)==1:
        compare_code()
        compare_boot()
        check_profiles()
    else:
        raise SystemExit("Usage: python simulator/taurus_board_audit.py [--check]")
