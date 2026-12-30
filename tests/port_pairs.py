from fidelity_run import load, resolve, stock_catalog, configured
from pathlib import Path
from continuous import IO, PC
from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
import sys, csv
from concurrent.futures import ProcessPoolExecutor


def frame(payload):
    return b"UUUUU" + bytes([len(payload)]) + payload + bytes([sum(payload) % 256])


def probe(args):
    row, path = args
    name = row["name"]
    images = load(path)
    r = configured((row["id"], name, *images), cat=True, tuner=True)
    m = r.m
    m.ee[0x7FFF] = 8
    sites = {}

    def access(u, op, addr, size, value, _):
        sites.setdefault(addr - IO, set()).add(hex(u.reg_read(PC) & 0xFFFFF))

    regs = [0x6030, 0x6020, 0x6230, 0x6220]
    for k in regs:
        m.u.hook_add(
            UC_HOOK_MEM_READ if k & 16 else UC_HOOK_MEM_WRITE,
            access,
            begin=IO + k,
            end=IO + k + 3,
        )
    r.advance(3000)

    def test(ch, msg):
        tx = m.tx[ch]
        i = len(tx)
        r.send(msg, ch, False)
        r.advance(r.time + (800 if ch and msg[-1] in (128, 153) else 250))
        b = bytes(tx[i:])
        return len(b), b[:4].hex()

    res = [test(0, b"FA;"), test(0, b"IF;"), test(0, frame(b"\x80")), test(1, b"FA;")]
    for x in (128, 129, 144, 148, 153):
        res.append(test(1, frame(bytes([x]))))
    res.append(test(1, frame(bytes([148, 42, 1, 168, 192]))))
    light = [m.c.get(0x1F803420)]
    for cmd in (131, 130):
        test(1, frame(bytes([cmd])))
        light.append(m.c.get(0x1F803420))
    x = images[0]
    masks = [
        0x8170 + int.from_bytes(x[j + 4 : j + 6], "little", signed=True)
        for j in range(0, len(x) - 28, 4)
        if x[j : j + 4] == bytes.fromhex("00000392")
        and x[j + 6 : j + 8] == bytes.fromhex("8293")
        and bytes.fromhex("24104300") in x[j + 8 : j + 28]
    ]
    if name == "31_07_18_C_15s.pk2":
        masks = [0x424 + m.u.mem_read(0x42A, 1)[0]]
    alt = [""] * 4
    if not res[0][0] and masks:
        addr = masks[0]
        old = m.u.mem_read(addr, 1).hex()
        m.u.mem_write(addr, bytes(1))
        alt = [hex(addr), old, test(0, b"FA;")[0], test(0, b"IF;")[0]]
        m.u.mem_write(addr, bytes.fromhex(old))
    left = [len(m.rx[0]), len(m.rx[1])]
    # Independent AUX trial with manual band selection and varied antenna assignments.
    r = configured((row["id"], name, *images), tuner=True)
    m = r.m
    m.ee[0x8044] = m.ee[0x8029]
    base = 0x8001 if m.rf["bands"] == 10 and name.endswith(".pk1") else 0x8100
    for j in range(m.rf["bands"]):
        m.ee[base + j * 2] = 1 + j % (6 if name.endswith(".pk1") else 4)
    r.advance(9600)
    aux = r.p.i2c.chips.get(33)
    word = hex(aux.word) if aux and not any(aux.reg[:2]) else ""

    def sample():
        return [hex(aux.word) if word else "", hex(m.i2c.word(32) >> 10 & 63)]

    changes = sample()[1:]
    for key in (3, 4, 1):
        r.press(key)
        r.advance(r.time + 800)
        changes.extend(sample())
    for port in (2, 1):
        if port == 1:
            r.press(1)
            r.advance(r.time + 800)
        r.setptt(port)
        r.advance(r.time + 400)
        changes.append(sample()[0])
        r.setptt(0)
        r.advance(r.time + 400)
    return [
        name,
        *light,
        word,
        *changes,
        *alt,
        *[n for n, _ in res],
        *[s for _, s in res],
        *left,
        *[" ".join(sorted(sites.get(k, ()))) for k in regs],
        int(b"IP ADDR" in images[0]),
        int(b"BLUETOOTH PORT ENABLED" in images[0]),
    ]


if __name__ == "__main__":
    paths = [(r, resolve(r, [Path(sys.argv[1])])) for r in stock_catalog()]
    if len(sys.argv) > 3:
        print(probe(paths[int(sys.argv[3])]))
    else:
        with open(sys.argv[2], "w", newline="") as f, ProcessPoolExecutor(7) as pool:
            w = csv.writer(f, lineterminator="\n")
            fields = "FA IF lcd_on_ant FA_on_remote lcd inputs status id_reply power announce".split()
            w.writerow(
                [
                    "name",
                    "oc3",
                    "off83",
                    "restore82",
                    "aux21",
                    "ant20",
                    "band21",
                    "band20",
                    "ant21",
                    "selected20",
                    "input21",
                    "input20",
                    "ptt2",
                    "ptt1",
                    "mask_ram",
                    "before",
                    "alt_FA",
                    "alt_IF",
                    *fields,
                    *["prefix_" + n for n in fields],
                    "rx1_left",
                    "rx2_left",
                    "U1RX",
                    "U1TX",
                    "U2RX",
                    "U2TX",
                    "ip_text",
                    "bt_text",
                ]
            )
            for row in pool.map(probe, paths):
                w.writerow(row)
                f.flush()
