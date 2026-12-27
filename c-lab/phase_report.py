"""Export the captured queue and compare signal timing across the RA7 group."""

from bias_report import summary
from pathlib import Path
import json, csv, sys, html
from collections import defaultdict

d = Path(sys.argv[1])
runs = [json.loads(x) for x in (d / "sites2.jsonl").read_text().splitlines()]
with (d / "queue.csv").open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow("offset ms head tail pending countdown lcd_writes last_event ra".split())
    for r in runs:
        for t, k, v, pc, ra, st in r["events"]:
            if k == "queue":
                w.writerow([r["d"], t, *v, ra])
rows = defaultdict(list)
for line in (d / "sweep.jsonl").read_text().splitlines():
    r = json.loads(line)
    x = summary(r, 2)
    assert x["first"] is not None
    rows[r["build"]].append(dict(offset=r["offset"], **x))
assert len(rows) == 14 and all(
    [x["offset"] for x in group] == list(range(-112, 129, 16))
    for group in rows.values()
)
with (d / "phase.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, rows[next(iter(rows))][0])
    w.writeheader()
    for g in rows.values():
        w.writerows(g)
body = (
    """<!doctype html><meta charset=utf-8><title>CPU1 timing | Startup Lab</title>
<style>body{font:16px system-ui;color:#192c3b;background:#f6f7f7;max-width:1240px;margin:36px auto;padding:0 24px}h1{letter-spacing:-1px;margin:.25em 0}h3{font-size:14px;color:#375165}table{border-spacing:3px;font:14px monospace;width:100%}td{text-align:center;padding:7px 4px;border-radius:4px}th{text-align:left;padding:5px}.a{background:#bfe6df}.b{background:#bcd5fa}.c{background:#ffbd99}.d{background:#ddd}span{padding:4px 8px;border-radius:6px;display:inline-block;margin:3px}section{overflow:auto}p{max-width:960px;line-height:1.5}td:hover,td:focus{outline:2px solid #112943}output{display:block;padding:14px;background:#192c3b;color:white;font:15px monospace}</style>
<h3>STARTUP LAB &nbsp; / &nbsp; COUNTER INPUT &nbsp; / &nbsp; PTT HELD</h3>
<h1>When the first routing command arrives</h1>
<p>Each cell gives milliseconds from the 14.060 to 7.140 MHz change. Column headings vary the initial 750 ms dwell. Hover over or focus a cell for the underlying signals. Colors describe logic levels throughout routing, not measured RF or safety.</p>
<span class=a>RF1 high, RA7 low</span><span class=b>RF1 low, RA7 low</span><span class=c>RF1 low, RA7 high</span>
<section><table><tr><th>Offset (ms)</th>"""
    + "".join(f"<td>{i:+}</td>" for i in range(-112, 129, 16))
    + "</tr>"
)
for name, g in rows.items():
    body += "<tr><th>" + html.escape(name) + "</th>"
    for x in g:
        a, b = x["rf1_window"], x["ra7_window"]
        key = {("1", "0"): "a", ("0", "0"): "b", ("0", "1"): "c"}.get((a, b), "d")
        desc = f"{name}   {x['offset']:+} ms   |   commands {x['first']} to {x['last']} ms   |   RF1 {a}   RA7 {b}   CPU2 RF0 {x['rf0_window']}   KIN {x['kin_window']}"
        body += f'<td class={key} tabindex=0 title="{html.escape(desc)}">{x["first"]:g}</td>'
    body += "</tr>"
body += """</table></section><output>Choose a sample to inspect the command window.</output>
<h2>September 2022 &middot; two samples</h2>
<p><b>0 ms offset</b> &nbsp; Event 3 queues at 102 ms. The processor is servicing event 2 with LCD writes. RF1 returns low at 167 ms and RA7 high at 172 ms. Filter commands appear at 192 ms.</p>
<p><b>+16 ms offset</b> &nbsp; Event 3 queues at 99.5 ms. The first changed output appears at 108.5 ms while RF1 is still high and RA7 low.</p>
<script>for(const c of document.querySelectorAll('td[title]'))c.onfocus=c.onpointerenter=()=>document.querySelector('output').textContent=c.title</script>"""
(d / "phase.html").write_text(body, encoding="utf8")
