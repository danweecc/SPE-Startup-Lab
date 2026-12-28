"""Generate the package-pin comparison from captured control writes."""

from pathlib import Path
import re, csv, json
from collections import Counter
from html import escape
from flash import catalog

base = Path(__file__).resolve().parent.parent
out = base / "hardware"
samples = [json.loads(x) for x in (out / "io.jsonl").read_text().splitlines()]
assert [x["name"] for x in samples] == [x["name"] for x in catalog()] and len(
    samples
) == 37
groups = ["2K-FA", "1.3K-FA", "1.5K-FA", "1.5K Taurus", "1K Taurus"]


def group(x):
    return groups[int(x["name"][-1]) - 1]


sizes = Counter(map(group, samples))
models = [g + " (" + str(sizes[g]) + ")" for g in groups]
fields = ["CPU", "Pin", "Pad", "2011 2K net", *models]
pins = list(csv.DictReader((base / "evidence/gpio.csv").open()))
assert len({(r["CPU"], int(r["package_pin"])) for r in pins}) == 200
bus = {
    "0x5000": ("I2C1", [56, 57]),
    "0x5200": ("I2C2", [58, 59]),
    "0x5800": ("SPI1", [53, 54, 55]),
    "0x5a00": ("SPI2", [10, 11, 12]),
    "0x6000": ("U1", [51, 52]),
    "0x6200": ("U2", [49, 50]),
    "0x7000": ("PMP", [3, 4, 5, 44, 81, 82, 93, 94, 98, 99, 100]),
}
for i, pin in enumerate([72, 76, 77, 78, 81]):
    bus[hex(0x3000 + 512 * i)] = (f"OC{i + 1}", [pin])
for i, pin in enumerate([68, 69, 70, 71, 79]):
    bus[hex(0x2000 + 512 * i)] = (f"IC{i + 1}", [pin])


def describe(x, pin, pad):
    if not pad.startswith("R"):
        return "fixed"
    if pad in ["RC12", "RC15"]:
        return "OSC?"
    a = ord(pad[1]) - 65
    b = 1 << int(pad[2:])
    kinds = []
    if pin == 8 and "0xc00" in x["external"]:
        kinds.append("T4CK")
    if pad[1] == "B" and int(pad[2:]) in x["adc"]:
        kinds.append("AN" + pad[2:])
    for reg, (label, indices) in bus.items():
        if pin in indices and reg in x["enabled"]:
            kinds.append(label)
    if x["inp"][a] & b:
        kinds.append("I")
    if x["out"][a] & b:
        kinds.append("O" + ("±" if x["lo"][a] & x["hi"][a] & b else ""))
    return "+".join(kinds) or "—"


def summary(values):
    counts = Counter(values)
    if len(counts) == 1:
        return next(iter(counts))
    return ", ".join(f"{k} ×{n}" for k, n in counts.most_common())


rows = []
with (out / "pin-builds.csv").open("w", newline="", encoding="utf8") as f:
    w = csv.writer(f)
    w.writerow(["CPU", "Pin", "Pad", "2011 2K net", *[x["name"] for x in samples]])
    for r in pins:
        cpu = r["CPU"]
        pin = int(r["package_pin"])
        pad = re.search(r"R[A-G]\d+\b", r["pad"].rstrip("_"))
        label = pad[0] if pad else r["pad"]
        if not pad:
            pad = re.search(r"R[A-G]\d+", r["pad"])
            if pad:
                label = pad[0]
        head = ["CPU1" if cpu == "M" else "CPU2", str(pin), label, r["2K_2011_signal"]]
        values = [describe(x[cpu], pin, label) for x in samples]
        w.writerow(head + values)
        rows.append(
            (
                head
                + [
                    summary([v for x, v in zip(samples, values) if group(x) == g])
                    for g in groups
                ],
                len(set(values)) > 1,
            )
        )
assert all(r[2].startswith("R") or r[4] == "fixed" for r, _ in rows)
with (out / "pins.csv").open("w", newline="", encoding="utf8") as f:
    w = csv.writer(f)
    w.writerow(fields)
    w.writerows(r for r, _ in rows)
intro = """# CPU pin comparison by model

[Hardware index](README.md) · [All models CSV](pins.csv) · [One column per firmware](pin-builds.csv) · [Download interactive filter](pins.html) · [Raw SFR evidence](io.jsonl)

[CPU1](#cpu1) · [CPU2](#cpu2) · [Expander directions](#expanders) · [Peripheral counts](#peripheral-counts)

**Read each row across.** Pin numbers follow the 100-pin PIC32MX360F512L on the 2011 2K-FA drawings, pages 18 and 26. Only the reference net column comes from those drawings. Other model columns describe firmware behaviour on that pinout. The board traces, installed MCU package and external signal destinations remain unverified on other hardware. The original 1K-FA has a different controller. Only the 1K Taurus has a column.

- **I / O** means an explicit input or output direction write. **O±** means both output levels were commanded while configured for output, including initialization. I+O means both directions were seen. A bulk port write can include unconnected pins.
- **AN** means a conversion was observed. UART (U), IC, OC, SPI, I2C and PMP mean the peripheral was enabled and the pad is a candidate on that package. They do not prove that every pin was driven. In particular the peripheral can override TRIS. Chip selects and UART handshakes are excluded from automatic peripheral assignment.
- **—** means insufficient evidence. **fixed** identifies dedicated pins. **OSC?** denotes oscillator pads with an unverified external circuit. A cell with × counts shows how many packages exhibited each pattern. The totals count builds, including repeated code.
- Bold pin numbers flag differing observations. A direction difference can reflect startup code clearing unused ports. It cannot be used to allocate a spare pin.

## Main differences

* Only the six 2K builds sampled CPU2 AN3/4/5 (pins 22/21/20). The 2K drawing labels the corresponding rails +12 V, −12 V and +5 V. The other 31 configured those pads as outputs in some revisions or left them unresolved.
* All 31 smaller/Taurus builds enabled CPU2 OC2 (RD1, pin 76). None of the 2K captures enabled OC2. The 2K drawing leaves this pad unassigned. The [OC2 study](BOARDS.md) links the second PWM demand to IC3/4 in 13 builds. Physical fan connectors remain unknown. OC1 is common.
* CPU1 RA7 (92) and RG14 (95) are useful revision discriminators. See the per-build CSV. A change of output state does not establish what those pins drive.
* The CPU1 PMP configuration and keyboard lookup were common. See [LCD](LCD.md) and [panel](PANEL.md). CPU1 IC1 was enabled. The IC2 alternate function on the fan 5 pad is not evidence that firmware used input capture there.
* CPU2 PTT requests and PA, filter and ATU commands travel over different interfaces. See [controls](CONTROL.md) and [relay paths](RELAYS.md) for functional interpretation.

## Expanders

These are final direction registers in the virtual I²C devices. Each pair is hexadecimal IODIRA / IODIRB. A set bit denotes input. A missing access does not prove absence of a physical device. The processor buses are independent.

"""


def table(lines):
    return "".join(
        "| " + " | ".join(line) + " |\n"
        for line in [lines[0], ["---"] * len(lines[0]), *lines[1:]]
    )


extra = [["Bus / device", *models]]
for cpu in "MP":
    for addr in sorted(set(k for x in samples for k in x[cpu]["expanders"])):

        def direction(x):
            val = x[cpu]["expanders"].get(addr)
            return "%02X/%02X" % tuple(val) if val else "—"

        extra.append(
            [("CPU1" if cpu == "M" else "CPU2") + " " + addr]
            + [
                summary([direction(x) for x in samples if group(x) == g])
                for g in groups
            ]
        )
resources = [["Resource", *models]]
for cpu, name in [("M", "CPU1"), ("P", "CPU2")]:
    for reg, (label, _) in list(bus.items()) + [
        (hex(0x600 + 512 * i), (f"T{i + 1}", [])) for i in range(5)
    ]:
        if any(reg in x[cpu]["enabled"] for x in samples):
            resources.append(
                [
                    name + " " + label,
                    *[
                        str(
                            sum(
                                reg in x[cpu]["enabled"]
                                for x in samples
                                if group(x) == g
                            )
                        )
                        for g in groups
                    ],
                ]
            )
    for channel in sorted(set(i for x in samples for i in x[cpu]["adc"])):
        resources.append(
            [
                name + " AN" + str(channel),
                *[
                    str(sum(channel in x[cpu]["adc"] for x in samples if group(x) == g))
                    for g in groups
                ],
            ]
        )
ext = [["Bus", "Pin", "2K reference", *models]]
for cpu in "MP":
    for addr in sorted(set(k for x in samples for k in x[cpu]["expanders"])):
        for bit in range(16):
            ref = "?"
            if cpu=="P" and addr=="0x21":
                ref=["AUX_A_1","AUX_B_1","AUX_C_1","AUX_D_1","/AUX_EN_1","/AUX_RLY_1","/PORT_B0","AUX_A_2","AUX_B_2","AUX_C_2","AUX_D_2","/AUX_EN_2","/AUX_RLY_2","/PORT_B1","/PORT_B2","NC"][bit]
            if cpu == "M" and addr == "0x20":
                ref = "C" + str(bit) if bit < 10 else "ANT" + str(bit - 9)
            if cpu == "M" and addr == "0x21":
                ref = (
                    ["L" + str(k) for k in range(7)]
                    + [
                        "K_OUT",
                        "C route",
                        "C route",
                        "Filter",
                        "Filter",
                        "Filter",
                        "?",
                        "?",
                        "?",
                    ]
                )[bit]

            def role(x):
                val = x[cpu]["expanders"].get(addr)
                if not val:
                    return "—"
                if cpu=="M" and addr=="0x22":
                    return "O "+["6/4 m" if group(x)=="1.3K-FA" else "6 m","10 m","12 m","15 m","17 m","20 m","30 m","40/60 m","80 m","160 m",*(["low"]*5),"60 m"][bit]
                return "I" if val[bit // 8] & (1 << (bit % 8)) else "O"

            ext.append(
                [
                    ("CPU1" if cpu == "M" else "CPU2") + " " + addr,
                    "AB"[bit // 8] + str(bit % 8),
                    ref,
                    *[
                        summary([role(x) for x in samples if group(x) == g])
                        for g in groups
                    ],
                ]
            )
with (out / "expander-pins.csv").open("w", newline="", encoding="utf8") as f:
    csv.writer(f).writerows(ext)
doc = (
    intro
    + table(extra)
    + """
The all-output 0x21 exception is 17_05_11_A.pk1. At CPU1 0x21, EC leaves B2 and B3 as inputs but E0 makes them outputs. Do not transfer the complete 2K filter decoder mapping to smaller units. The [band study](BOARDS.md) decodes 0x22 on all 31 smaller builds. The bus trace establishes an accessed address without identifying the physical IC or its loads.

[64 expander positions as CSV](expander-pins.csv). Direction reflects final virtual register state. Reference names are provisional, particularly B2–B4 on CPU1 0x21. Each question mark denotes an unresolved load.

"""
    + table(ext)
    + """
## Peripheral counts

Cells count builds with an observed enable or ADC conversion. CPU1 uses an external Timer 4 clock on RC3 in every build. The 32-bit timer uses Timer 5 as its upper half. There need not be a separate Timer 5 enable. See [frequency counter](../RF-COUNTER.md). CPU2 Timer 2 and OC2 are enabled on the 31 non-2K builds. Their shared occurrence does not prove a particular timer selection or load. All 31 write nonzero OC2RS in the extended heat test. The shorter pin survey captured one case with only zero. The register observations are in the raw file.

"""
    + table(resources)
    + """
## Method

[io_survey.py](../io_survey.py) hooks writes to PIC32 TRIS, PORT, LAT and their CLR/SET/INV aliases. It also records peripheral enables, ADC channels and expander directions. Each pair boots with synthetic tuner data, then receives LCD, antenna, band, OPERATE, both PTT and input stimuli. Requests may be ignored by the application. Whole-port reads are deliberately excluded as proof of individual input use. Earlier [pin inventory](../gpio.csv) supplies reference net names. See the [Microchip register map](https://ww1.microchip.com/downloads/en/devicedoc/pic32mx_datasheet_v2_61143b.pdf#page=113).

Regenerate the tables with Python 3.12 and the root requirements installed. Only the first two commands require native execution and the private library. Run the last command alone to rebuild from the published observations.

    python fast_blocks.py
    python io_survey.py PATH_TO_LIBRARY hardware/io.jsonl
    python io_report.py
"""
)
for cpu in ["CPU1", "CPU2"]:
    doc += (
        "\n## "
        + cpu
        + "\n\n"
        + table(
            [fields[1:]]
            + [
                [("**" + r[1] + "**" if diff else r[1]), *r[2:]]
                for r, diff in rows
                if r[0] == cpu
            ]
        )
    )
(out / "PINS.md").write_text(doc, encoding="utf8")
html = (
    """<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>SPE • Processor pin comparison</title>
<style>body{margin:2%;font:15px system-ui;color:#122a36;background:#f5f8fa}h1{margin:0}section{max-height:69vh;overflow:auto}td,th{padding:7px;border-bottom:1px solid #d1dee4;text-align:left}table{border-spacing:0;width:100%;background:white}th{position:sticky;top:0;background:#11364a;color:white}tr.diff{background:#fff1ce}tr:hover td{background:#cef2e6}input,select{padding:7px;margin:4px}output{font-weight:bold}</style>
<h1>SPE · CPU pin comparison</h1><p>2011 2K-FA reference pinout. Other columns show simulated firmware activity only. I / O = direction written, ± = both levels, AN = sampled, other peripheral = enabled, — = unresolved. Amber rows vary between builds. × indicates build counts.</p>
<select id="cpu" aria-label="Processor"><option value="">Both CPUs</option><option>CPU1</option><option>CPU2</option></select>
<input id="q" type="search" placeholder="Pin, pad, net or peripheral" aria-label="Find pin">
<label><input id="diff" type="checkbox">Differences only</label> <output id="count"></output>
<section><table><thead><tr>"""
    + "".join("<th>" + escape(v) + "</th>" for v in fields)
    + "</tr></thead><tbody>"
)
for row, diff in rows:
    html += (
        '<tr class="'
        + ("diff" if diff else "")
        + '">'
        + "".join("<td>" + escape(v) + "</td>" for v in row)
        + "</tr>\n"
    )
html += r"""</tbody></table></section>
<script>
const el=id=>document.getElementById(id);
function update(){
let n=0;
const q=el('q').value.trim().toLowerCase();
for(const row of document.querySelectorAll('tbody tr')){
const match=/^\d+$/.test(q)?row.cells[1].textContent===q:Array.from(row.cells).some(c=>c.textContent.toLowerCase().includes(q));
row.hidden=!match||(el('cpu').value && row.cells[0].textContent!==el('cpu').value)||(el('diff').checked&&!row.classList.contains('diff'));
if(!row.hidden)n++;
}
el('count').textContent=n+' / 200 pins';
}
document.addEventListener('input',update);update();
</script></html>"""
(out / "pins.html").write_text(html, encoding="utf8")
print(len(rows), "positions,", sum(diff for _, diff in rows), "vary")
