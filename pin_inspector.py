"""Sample virtual signals without reading side-effecting device registers."""

from collections import deque
from functools import lru_cache

from flash import catalog
from wiring import inventory, read


@lru_cache(None)
def sites(name):
    result = {
        (r["cpu"], r["pin"]): (r["direction"], r["edges"])
        for r in read("pin-sites")
        if r["build"] == name
    }
    for r in read("adc-survey"):
        if r["build"] == name:
            key = ("CPU1" if r["side"] == "M" else "CPU2", "RB" + r["AN"])
            d, e = result.get(key, ("", ""))
            result[key] = (d or "analog", "ADC " + r["request_PC"])
    return result


def match(r):
    if r is None:
        return
    for item in catalog():
        if item["name"] == r.package_name and [x["sha"] for x in item["images"]] == [
            r.m.spec["sha"],
            r.p.spec["sha"],
        ]:
            return item["name"]


def sample(r, name):
    for (bus, key), (pin, pad, ref, evidence, family, obs) in inventory()[name].items():
        c = r.m if bus.startswith("CPU1") else r.p
        direction, writers = sites(name).get((bus, key), ("", ""))
        state = ""
        if " " in bus:
            chip = c.i2c.chips.get(int(bus.split()[1], 16))
            if chip is not None:
                bank, bit = ord(key[0]) - 65, int(key[1:])
                direction = "in*" if chip.reg[bank] >> bit & 1 else "out*"
                state = f"LAT {chip.reg[20 + bank] >> bit & 1}"
        elif key.startswith("R"):
            bank, bit = ord(key[1]) - 65, int(key[2:])
            state = (
                f"IN {c.pins(bank) >> bit & 1}  LAT {c.lines.get(bank, 0) >> bit & 1}"
            )
            if writers.startswith("ADC "):
                state += f"  AN{bit}={c.adc[bit]}"
        yield (bus, pin, pad, ref, direction, state, writers, evidence, family, obs)


def window(ui):
    import tkinter as tk
    from tkinter import ttk

    w = tk.Toplevel(ui.root)
    w.title("Motherboard inspector • read only")
    w.geometry("1120x620")
    bar = ttk.Frame(w)
    bar.pack(fill="x")
    title = tk.StringVar(master=w)
    ttk.Label(bar, textvariable=title).pack(side="left", padx=8)
    query = tk.StringVar(master=w)
    ttk.Entry(bar, textvariable=query).pack(side="right", padx=8, pady=6)
    ttk.Label(bar, text="Filter").pack(side="right")
    ttk.Label(
        w,
        text="IN = virtual stimulus    LAT = output latch    Direction = stock trace (* live expander)    PC = stock latch edge or ADC request    Blank = unknown",
    ).pack(anchor="w", padx=8)
    frame = ttk.Frame(w)
    frame.pack(fill="both", expand=True)
    columns = [
        "Bus",
        "Pin",
        "Pad",
        "2011 2K net",
        "Dir",
        "Sample",
        "PC",
        "Evidence",
        "Family",
        "Observed",
    ]
    tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse")
    for k, width in zip(columns, [100, 42, 68, 127, 65, 169, 140, 132, 90, 100]):
        tree.heading(k, text=k)
        tree.column(k, width=width, minwidth=35)
    scroll = ttk.Scrollbar(frame, command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    tree.pack(fill="both", expand=True)
    detail = tk.StringVar(master=w)
    ttk.Label(w, textvariable=detail, wraplength=1050).pack(anchor="w", padx=8)
    log = tk.StringVar(master=w)
    ttk.Label(w, textvariable=log, justify="left").pack(anchor="w", padx=8, pady=5)
    history = deque(maxlen=5)
    previous = {}
    rig = None
    last_query = None

    def tick():
        nonlocal last_query
        nonlocal rig
        r = ui.r
        if rig is not r:
            rig = r
            previous.clear()
            history.clear()
            tree.delete(*tree.get_children())
        name = match(r)
        title.set(
            f"{name}    {r.time:.1f} ms"
            if name
            else "Load a recognized stock application pair"
        )
        shown = set()
        q = query.get().strip().lower()
        if q != last_query:
            tree.delete(*tree.get_children())
            last_query = q
        for i, row in enumerate(sample(r, name) if name else ()):
            key = str(i)
            if key in previous and previous[key][5] != row[5]:
                history.appendleft(
                    f"{r.time:.1f} ms    {row[0]} {row[2]}    {previous[key][5]} → {row[5]}"
                )
            if q in " ".join(row).lower():
                shown.add(key)
                if not tree.exists(key):
                    tree.insert("", "end", iid=key, values=row)
                elif previous.get(key) != row:
                    tree.item(key, values=row)
            previous[key] = row
        for key in tree.get_children():
            if key not in shown:
                tree.delete(key)
        selected = tree.selection()
        detail.set(
            "   ".join(previous[selected[0]])
            if selected and selected[0] in shown
            else "Select a row to view all fields."
        )
        log.set(
            "Recent sampled changes across all pins • short pulses can be missed\n"
            + "\n".join(history)
        )
        w.after(250, tick)

    tick()
    return w
