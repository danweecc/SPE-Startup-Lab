"""Validate and summarize independent LCD, CPU1 mirror and UART observations."""

import json, csv, sys
from pathlib import Path
from flash import catalog

folder = Path(__file__).resolve().parent.parent / "hardware"
results = list(map(json.loads, Path(sys.argv[1]).read_text().splitlines()))
assert len(results) == 37 and [x["name"] for x in results] == [
    x["name"] for x in catalog()
]
counts = [0, 0]
keys = "ms text_cells text text_changed text_old text_by_next attr_cells attr attr_changed attr_old attr_by_next writes status unselected read_data cmd_21 cmd_24 cmd_c0 cmd_c4".split()
with (folder / "render-phases.csv").open("w", encoding="utf8", newline="") as f:
    w = csv.writer(f)
    w.writerow(
        [
            "firmware",
            "mirror_offset",
            "stage",
            *keys,
            "mirror_matches",
            "UART_length",
            "checksum",
            "UART_matches_RAM",
            "UART_matches_LCD",
            "burst_start_ms_from_first",
            "text_writes_per_burst",
        ]
    )
    for row in results:
        assert row["attrs"] == [0, 5] and row["base"] is not None
        for phase, v in row["rows"].items():
            assert v["emulator"] and v["mirror"] == (phase != "ram_only")
            assert not v.get("read_data") and not v.get("cmd_b0")
            if phase not in ("boot", "settle"):
                for i, p in enumerate(["text", "attr"]):
                    n = v.get(p + "_changed", 0)
                    assert n == v.get(p + "_old", 0) == v.get(p + "_by_next", 0)
                    counts[i] += n
            if phase in ("standby_query", "menu_query", "ram_only"):
                assert v["length"] == 371 and v["checksum"] and v["reply_ram"]
                assert v["differing"] == ([39, 359] if phase == "ram_only" else [])
            if phase == "ram_only":
                assert not v.get("writes")
            bursts = v["bursts"]
            w.writerow(
                [
                    row["name"],
                    hex(row["base"]),
                    phase,
                    *[v.get(k, 0) for k in keys],
                    v["mirror"],
                    *[
                        v.get(k, "")
                        for k in ("length", "checksum", "reply_ram", "reply_lcd")
                    ],
                    " ".join(str((b[0] - bursts[0][0]) / 2) for b in bursts),
                    " ".join(str(b[2]) for b in bursts),
                ]
            )
print("Matched changes", counts)
svg = [
    '<svg xmlns="http://www.w3.org/2000/svg" width="920" height="790" viewBox="0 0 920 790" font-family="Segoe UI,Arial,sans-serif" fill="#163444">',
    '<rect width="920" height="790" fill="#f6f9fc"/>',
]


def label(x, y, text, size=15, bold=400):
    svg.append(
        f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{bold}">{text}</text>'
    )


label(24, 34, "Where the stock firmware writes", 24, 700)
label(
    24,
    58,
    "Each grid represents 40 × 8 LCD character positions. The two planes are addressed separately.",
)
colors = ["#dce5ed", "#078d92", "#d76622"]
for i, title in enumerate(
    ["Untouched", "Rewritten with same value", "Changed at least once"]
):
    x = [24, 204, 512][i]
    svg.append(f'<rect x="{x}" y="76" width="14" height="14" fill="{colors[i]}"/>')
    label(x + 20, 89, title)
label(24, 123, "CHARACTER CODES", 14, 700)
label(480, 123, "ATTRIBUTES", 14, 700)
for j, (i, stage, title) in enumerate(
    [
        (7, "temp_step", "1.3K V3  ·  Temperature step"),
        (7, "move", "1.3K V3  ·  Move SET selection"),
        (7, "menu", "1.3K V3  ·  Enter SET"),
        (7, "keyed_idle", "1.3K V3  ·  Steady PTT, 500 ms"),
        (5, "keyed_idle", "2K  ·  Steady PTT, 500 ms"),
    ]
):
    row = results[i]["rows"][stage]
    label(24, 151 + 126 * j, title, 16, 600)
    label(
        480,
        151 + 126 * j,
        str(row["text"]) + " text writes  /  " + str(row["attr"]) + " attribute writes",
        14,
    )
    for plane, x in [("text", 24), ("attr", 480)]:
        m = row["maps"]
        assert sum(m[plane]) == row[plane]
        for k, n in enumerate(m[plane]):
            color = colors[2 if m["new_" + plane][k] else int(n > 0)]
            svg.append(
                f'<rect x="{x + k % 40 * 10.4:.1f}" y="{161 + j * 126 + k // 40 * 10.4:.1f}" width="9.4" height="9.4" fill="{color}"/>'
            )
svg.append("</svg>")
(folder / "render-map.svg").write_text("\n".join(svg) + "\n", encoding="utf8")
