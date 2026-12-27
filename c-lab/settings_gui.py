"""Local editor for the replacement CPU1 guest only."""

import tkinter as tk
from tkinter import messagebox, ttk

from settings import FLAGS, RATES, choices, layout, summary, transaction


def combo(parent, values, current, width=16):
    box = ttk.Combobox(parent, state="readonly", values=values, width=width)
    box.set(str(current))
    box.pack(side="left", padx=5)
    return box


def line(parent, title):
    frame = ttk.Frame(parent)
    frame.pack(fill="x", pady=3)
    ttk.Label(frame, text=title, width=19).pack(side="left")
    return frame


class Editor:
    def __init__(self, root, path):
        self.path = path
        self.root = root
        i, n, data, _ = transaction(path)
        self.base = (i, n, data)
        r = summary(i, n, data, [])
        root.title("Startup Lab   /   CPU1 settings")
        outer = ttk.Frame(root, padding=15)
        outer.pack(fill="both", expand=True)
        ttk.Label(
            outer,
            text=f"{r['file']}    |    {path.name}    |    Revision {n}",
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            outer,
            text="Private virtual EEPROM only. Blank or unchanged fields are preserved.",
        ).pack(anchor="w", pady=5)
        tabs = ttk.Notebook(outer)
        tabs.pack(fill="both", expand=True)

        def tab(title):
            frame = ttk.Frame(tabs, padding=12)
            tabs.add(frame, text=title)
            return frame

        self.fields = []

        def track(box, action):
            self.fields.append((box, box.get(), action))

        page = tab("CAT")
        self.radios = []
        for k in ("cat1", "cat2"):
            current = r[k]
            group = ttk.LabelFrame(page, text=k.upper(), padding=10)
            group.pack(fill="x", pady=6)
            options = {
                " / ".join(v for v in (x["radio"], x["model"], x["option"]) if v): x
                for x in choices(i)
            }
            name = next(
                (
                    label
                    for label, x in options.items()
                    if all(
                        (current.get(f) or "") == x[f]
                        for f in ("radio", "model", "option")
                    )
                ),
                "",
            )
            sel = combo(line(group, "Radio / mode"), list(options), name, 62)
            baud = combo(line(group, "Baud"), RATES, current.get("baud") or "")
            civ = combo(
                line(group, "CI-V address"),
                ["DISABLED"] + [f"{v:02X}h" for v in range(1, (layout(i) & 255) + 1)],
                current.get("civ") or "",
            )

            def refresh(event=None, s=sel, b=baud, c=civ, opts=options):
                x = opts.get(s.get(), {})
                b.configure(
                    state="readonly" if x.get("baud_index_offset") else "disabled"
                )
                c.configure(
                    state="readonly" if int(x.get("civ_max", 0)) else "disabled"
                )

            refresh()
            sel.bind("<<ComboboxSelected>>", refresh)
            self.radios.append(
                (k, options, sel, baud, civ, (sel.get(), baud.get(), civ.get()))
            )
            if current["warnings"]:
                ttk.Label(group, text=" / ".join(current["warnings"])).pack(anchor="w")
        page = tab("SET")
        for key in FLAGS:
            if key in r["flags"]:
                b = combo(line(page, key), ["0", "1"], int(r["flags"][key]))
                track(b, lambda p, v, k=key: p["set"].update({k: v == "1"}))
        if r["bank"] is not None:
            bank = r["bank"]
            track(
                combo(line(page, "Bank"), ["A", "B"], "AB"[bank] if bank < 2 else ""),
                lambda p, v: p["set"].update(bank=v),
            )
        ttk.Label(
            page,
            text="These are stored bits. START never enables the PA in the replacement CPU1.",
        ).pack(anchor="w", pady=10)
        from policy import ALSO, FIXED, MODES

        for k, v in r["controls"].items():
            maximum = {"port_index": 7, "light": 15, "contrast": 15, "fan": 2}[k]
            vals = list(range(1 if k == "fan" else 0, maximum + 1))
            box = combo(line(page, k), vals, v if v in vals else "")
            track(box, lambda p, v, k=k: p["set"].update({k: int(v)}))
        page = tab("Policy")
        for key, pol in r["policy"].items():
            group = ttk.LabelFrame(page, text=key, padding=6)
            group.pack(fill="x", pady=3)
            if i not in FIXED:
                mode = combo(line(group, "Switch mode"), MODES, pol["mode"])
                track(
                    mode,
                    lambda p, v, key=key: (
                        p.setdefault("policy", {}).setdefault(key, {}).update(mode=v)
                    ),
                )
            for field in ("tun", "rx"):
                bar = line(group, "Tunable" if field == "tun" else "Receive")
                for port, value in pol[field].items():
                    cell = ttk.Frame(bar)
                    cell.pack(side="left")
                    ttk.Label(cell, text="ANT" + port).pack()
                    vals = (
                        ["No", "Yes"]
                        if field == "tun"
                        else ["RTX", "ONLY"] + (["ALSO"] if i in ALSO else [])
                    )
                    box = combo(
                        cell, vals, vals[int(value)] if field == "tun" else value, 6
                    )

                    def set_port(p, v, field=field, port=port, key=key):
                        p.setdefault("policy", {}).setdefault(key, {}).setdefault(
                            field, {}
                        )[port] = v == "Yes" if field == "tun" else v

                    if field == "rx" and not pol["visible"]:
                        box.configure(state="disabled")
                    track(box, set_port)
        ttk.Label(
            page,
            text="Apply a mode change and reopen to refresh available ports. RX edits are blocked while hidden.",
        ).pack()
        scopes = {}
        for x in r["assignments"]:
            scope = x["scope"]
            if scope not in scopes:
                scopes[scope] = tab(scope)
                ttk.Label(
                    scopes[scope],
                    text="Band index, selected slot, then ports. Star = bypass. Port 0 clears a slot.",
                ).pack(anchor="w")
            row = line(scopes[scope], str(x["index"]))
            count = 3 if scope.startswith("input") else 2
            sel = combo(row, list(range(1, count + 1)), x["selected"] or "", 4)

            def choose_slot(p, v, s=scope, index=x["index"]):
                name = s[-1] if s.startswith("bank") else "IN" + s[-1]
                p.setdefault("selected", []).append(
                    {"scope": name, "index": index, "slot": int(v)}
                )

            track(sel, choose_slot)
            for j in range(count):
                port = x["slots"][j]["port"] if x["slots"] else ""
                if x["slots"] and x["slots"][j]["flag"]:
                    port = str(port) + "*"
                b = combo(
                    row,
                    [str(port) + suffix for port in range(7) for suffix in ("", "*")],
                    port,
                    6,
                )

                def assign(p, v, s=scope, index=x["index"], slot=j + 1):
                    label = s[-1] if s.startswith("bank") else "IN" + s[-1]
                    p["antennas"].append(
                        {
                            "scope": label,
                            "index": index,
                            "slot": slot,
                            "port": int(v.rstrip("*")),
                            "bypass": v.endswith("*"),
                        }
                    )

                track(b, assign)
        buttons = ttk.Frame(outer)
        buttons.pack(fill="x", pady=(12, 0))
        ttk.Button(buttons, text="Cancel", command=root.destroy).pack(side="left")
        ttk.Button(buttons, text="Preview changes", command=self.preview).pack(
            side="right"
        )

    def patch(self):
        p = {"set": {}, "antennas": []}
        for b, old, apply in self.fields:
            if b.get() != old:
                apply(p, b.get())
        for k, opts, s, b, c, old in self.radios:
            if (s.get(), b.get(), c.get()) == old:
                continue
            row = opts[s.get()]
            req = {f: row[f] for f in ("radio", "model", "option")}
            if row["baud_index_offset"] and b.get():
                req["baud"] = int(b.get())
            if int(row["civ_max"]) and c.get():
                req["civ"] = (
                    "DISABLED" if c.get() == "DISABLED" else int(c.get()[:-1], 16)
                )
            p[k] = req
        return p

    def preview(self):
        try:
            patch = self.patch()
            _, _, out, writes = transaction(self.path, patch, True, self.base)
            if not writes:
                messagebox.showinfo("Settings", "No EEPROM bytes would change.")
                return
            lines = [
                f"{a}   {self.base[2][int(a, 16)]:02X} -> {out[int(a, 16)]:02X}"
                for a in writes
            ]
            if messagebox.askokcancel(
                "Commit to virtual EEPROM?",
                f"{len(lines)} bus writes including dependencies\n"
                + "\n".join(lines[:22])
                + ("\n... see CLI preview for all writes" if len(lines) > 22 else ""),
            ):
                transaction(self.path, patch, False, self.base)
                self.root.destroy()
        except Exception as exc:
            messagebox.showerror("Settings not saved", str(exc))


def editor(path):
    root = tk.Tk()
    Editor(root, path)
    root.mainloop()
