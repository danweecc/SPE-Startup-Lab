"""I2C trace and experimental 2K-FA filter fault controls."""

import csv

from board_profiles import auxiliary
from panel import (
    BG,
    CARD,
    GOLD,
    INK,
    SUB,
    TEAL,
    btn,
    field,
    filedialog,
    label,
    pick,
    row,
    tk,
)


class BusPanel:
    def __init__(self, u, parent):
        self.u = u
        self.last = None
        label(
            row(parent, BG), "01    MCP23017 outputs    •    I²C1 on each CPU", TEAL, 11
        )
        self.words = label(row(parent), "", INK, 10, True)
        self.words.configure(width=63, height=6, justify="left")
        label(
            row(parent, BG),
            "02    Filter driver    •    Model-specific band outputs",
            TEAL,
            11,
        )
        self.status = label(row(parent), "", GOLD, 10, True)
        self.status.configure(height=3, justify="left")
        w = row(parent)
        self.fail = pick(w, ["No failure"] + [f"ISO{i} open" for i in range(1, 8)], 12)
        self.fail.bind("<<ComboboxSelected>>", self.change)
        self.freeze = tk.IntVar()
        self.use = tk.IntVar()
        for s, v in [("Stuck contacts", self.freeze), ("Drop +12V_F", self.use)]:
            tk.Checkbutton(
                w,
                text=s,
                variable=v,
                bg=CARD,
                fg=INK,
                selectcolor=BG,
                command=self.change,
            ).pack(side="left")
        label(
            row(parent),
            "Opto faults apply only to the 2K decoder. 22h shows logic levels.",
            SUB,
            9,
        )
        label(
            row(parent, BG),
            "03    Recent transactions    •    CPU-local ticks",
            TEAL,
            11,
        )
        w = row(parent)
        self.which = pick(w, ["Main", "Peer"], 8)
        label(w, "M 21h GPB input")
        self.bits = field(w, "00", 3)
        btn(w, "Set", self.inputs)
        btn(w, "Export both buses", self.export)
        self.frames = label(row(parent), "", INK, 10, True)
        self.frames.configure(height=8, width=63, justify="left")

    def inputs(self):
        bits = int(self.bits.get(), 16)
        if not 0 <= bits <= 255:
            raise ValueError("Enter one hex byte")
        self.u.r.board.strap = bits
        self.u.r.note(f"M 21h GPB input {bits:02X}")

    def change(self, e=None):
        f = self.u.r.board.filters
        f.failure = self.fail.current()
        f.stuck = bool(self.freeze.get())
        f.loss = bool(self.use.get())
        self.u.r.note(f"Filter open={f.failure} freeze={f.stuck} rail_loss={f.loss}")

    def export(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv")
        if not path:
            return
        with open(path, "w", newline="") as out:
            w = csv.writer(out)
            w.writerow(["CPU", "local_ticks", "7bit", "R/W", "transmitted_hex"])
            for n, c in zip("MP", (self.u.r.m, self.u.r.p)):
                for t, b in c.i2c.frames:
                    w.writerow(
                        [
                            n,
                            t,
                            hex(b[0] >> 1),
                            "R" if b[0] & 1 else "W",
                            bytes(b).hex(" "),
                        ]
                    )

    def draw(self):
        r = self.u.r
        f = r.board.filters
        if f != self.last:
            self.bits.delete(0, "end")
            self.bits.insert(0, "00")
            self.last = f
            self.fail.current(0)
            self.use.set(0)
            self.freeze.set(0)
        lines = ["CPU   Addr    IODIR B:A    OLAT B:A    Driven B:A"]
        for n, c in zip("MP", (r.m, r.p)):
            for a, m in sorted(c.i2c.chips.items()):
                lines.append(
                    f" {n}     {a:02X}        {m.reg[1]:02X}:{m.reg[0]:02X}       {m.reg[21]:02X}:{m.reg[20]:02X}         {m.word:04X}"
                )
        aux = r.p.i2c.chips.get(33)
        if aux is not None and not any(aux.reg[:2]):
            v = auxiliary(aux.word)
            lines.append(
                f"AUX codes {v['code1']:X}/{v['code2']:X} EN {v['enable1']}/{v['enable2']} RLY {v['relay1']}/{v['relay2']} PORT {v['route']} RG13 {r.m.lines.get(6, 0) >> 13 & 1}"
            )
        self.words.config(text="\n".join(lines))
        cfg = r.board.profile
        if cfg["path"] == "direct":
            value = getattr(f, "lines", None)
            band = getattr(f, "band", None)
            state = (
                "waiting"
                if value is None
                else f"22h {value:04X}   "
                + (band + " m" if band else "no settled code")
            )
            text = f"{cfg['model']}   {state}\nCPU2 fan PWM {cfg['fan']}    OC2RS {r.p.c.get(0x1F803220) & 65535}{('    RA6 ' + str((r.m.lines.get(0, 0) >> 6) & 1)) if cfg['power_pad'] else ''}\nK_OUT {r.m.i2c.word(33) >> 7 & 1}  RA7 {r.m.lines.get(0, 0) >> 7 & 1}  RF1 {r.m.lines.get(5, 0) >> 1 & 1}  RD6 {r.m.lines.get(3, 0) >> 6 & 1}  ALC mask {r.m.lines.get(6, 0) & 3}"
        elif f.valid:
            d = r.m.i2c.decode()
            pair = (
                f"K{2 * f.contacts - 1} / K{2 * f.contacts}" if f.contacts else "none"
            )
            text = f"2K-FA    FLT {f.command}    Opto output {f.coil}    Contacts {pair}\nL {d['L']}    C {d['C']}   IN/OUT {d['C_IN']}/{d['C_OUT']}   ANT mask {d['ant_mask']:02X}\nK_OUT command {r.m.i2c.word(33) >> 7 & 1}"
        else:
            text = "Decoder inactive. Raw outputs shown above."
        self.status.config(text=text)
        c = (r.m, r.p)[self.which.current()]
        from itertools import islice

        self.frames.config(
            text="\n".join(
                f"{t:8.1f}    {b[0] >> 1:02X}  {'R' if b[0] & 1 else 'W'}     {bytes(b).hex(' ').upper()[:38]}"
                for t, b in islice(reversed(c.i2c.frames), 8)
            )
        )
