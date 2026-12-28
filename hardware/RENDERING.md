# How SPE updates the LCD and answers a screen request

[Hardware guide](README.md) · [Wiring and command table](LCD.md) · [Measurements for 37 builds](render-phases.csv) · [Probe](../experiments/render_trace.py) · [Checks and figure](../experiments/render_report.py)

**CPU1 writes characters and attributes to the display controller, then mirrors those changes in its own RAM.** The controller generates pixels from character patterns. When the computer requests a screen, CPU1 copies its compact RAM representation into the serial reply. This explains why serial polling can return a full screen while the LCD bus is quiet.

This study covers 37 stock application pairs on disposable virtual boards. It excludes the original 1K-FA. The results refer to the stock renderer. The [replacement tile driver](../c-lab/TILE-PANEL-37.md) uses a different design.

## What Term actually draws

Static inspection of 17 Windows clients found the same cell-rendering pattern across the USB and RS-232 packages for 1.3K 2.5, 1.5K 1.1, 2K 2.3 and 2.1, and Taurus. The custom patterns for codes 0x80–0xDF matched the lab font byte for byte. Slots 0xE0–0xE6 were blank in these clients, so do not assume a newer custom character will appear remotely.

For example, in Term_13k_USB.exe the receive paths at 0x4039CB and 0x403BC2 fill a buffer at object offset 0x5B0. The loop at 0x4038CD reads 40 × 8 codes, tests bit (1 << row) in the column mask at 0x6F0, and draws at (6 × column, 8 × row). The routine at 0x402E3C looks up eight rows at 0x46B568 + 8 × code and handles reverse video locally. These are executable addresses for this example only. No live connection was used.

Term therefore receives character identities and attributes. Redefining the local character generator or drawing pixels on the amplifier does not update the PC font. For replacement firmware, maintain a compatible screen for legacy clients independently of the front panel. Future timing tests should separate glyph upload cost, changed-cell runs, partial graphics transfers and full refreshes.

## Three representations of the screen

| Location | Layout | Purpose |
|---|---|---|
| Controller text RAM | 40 × 8 character codes starting at 0x0C80 | Select a glyph for each cell |
| Controller attribute RAM | 40 × 8 bytes starting at 0x0000 | Normal 0 or reversed 5 in these traces |
| Controller character generator | ROM plus custom patterns starting at 0x1C00 | Turn each character into six dots across eight scan lines |
| CPU1 RAM | 320 codes in row order, then one byte per column packing the eight reverse bits | Maintain the screen used by the remote console |
| Serial LCD response | Frame offsets 9–328 and 329–368 | Carry those same 360 bytes. The preceding indicator byte is separate |

A literal 240 × 64 bitmap would occupy 1,920 packed bytes. The 360-byte record is sufficient because the client supplies its own matching glyph table. A change to that table alone can alter the appearance without changing a screen code. The record cannot describe arbitrary replacement graphics.

## Order of operations

The following addresses are for CPU1 in 08_06_26_A_V3.pk2. The 37 builds used **23 distinct RAM offsets**. Use the mirror_offset column of the CSV for a particular image.

1. At 0x9D005320 the character helper checks the 40-column and eight-row limits. It subtracts 0x20 from ordinary character values and passes codes with the high bit set through unchanged.
2. It positions the LCD RAM pointer with command 24 and sends the code with C4. The low-level helper checks status first. The call at 0x9D0053AC sends C4. The store at 0x9D0053CC then updates the corresponding CPU1 character byte.
3. An attribute argument of FF skips the attribute update. Otherwise it addresses the attribute plane, sends C4 at the call at 0x9D005404 and clears or sets the corresponding bit in CPU1 RAM at 0x9D005438 or 0x9D005444. The span routine also updates packed bits at 0x9D0057AC and 0x9D0057C8.
4. The serial response loop at 0x9D0056B0 reads one byte at 0x9D0056B4, accumulates the checksum and writes at destination offset 9 plus the index. Its loop bound is 0x168, or 360 bytes.

On this build the mirror occupies 0xA0000C00–0xA0000D67. For zero-based column x and row y the character offset is 40y + x. The reverse flag uses bit y at offset 320 + x. The similar-looking controller address 0x0C80 is on a different device.

A common operation uses three PMP writes for cursor command 21 and five for each plane (two address bytes, command 24, value and C4). This totals 13 selected writes and typically 26 posted status reads. C0 increments the address and is useful for spans. No LCD data-port read, Auto Write, pixel bit manipulation or screen-copy command appeared in these runs. This scope does not exclude other paths in untested screens.

## Does the whole screen get rewritten?

![LCD text and attribute writes by cell for five scenarios](render-map.svg)

Orange denotes a cell that changed at least once. Teal denotes a rewritten cell whose value never changed. Grey denotes a cell left alone. The examples use 08_06_26_A_V3.pk2 and 08_06_26_A.pk1.

| June 2026 1.3K V3 stimulus | Distinct text cells | Text writes | Value changes | Attribute writes | Selected PMP writes |
|---|---:|---:|---:|---:|---:|
| Stable standby, 1 s | 0 | 0 | 0 | 0 | 0 |
| Standby LCD request | 0 | 0 | 0 | 0 | 0 |
| Synthetic temperature step, 1.2 s | 5 | 10 | 3 | 10 | 130 |
| BAND+ | 210 | 219 | 19 | 219 | 2,856 |
| Steady PTT without drive, 500 ms | 141 | 705 | 0 | 705 | 9,210 |
| Enter SET | 320 | 603 | 459 | 609 | 7,875 |
| Move one selection right | 80 | 80 | 22 | 106 | 1,104 |
| Query the settled menu | 0 | 0 | 0 | 0 | 0 |

The temperature update touches a field. Moving the selection rewrites the bottom two text rows and changes 26 reverse bits across two 13-cell highlights. Entering SET covers the full page, including repeated writes to some cells. This is different from sending a single contiguous frame. A value change counts each transition, including temporary clearing and repainting.

### Differences across models

- **Standby** was quiet for 36 builds during the one-second window. The 2011 2K build rewrote 37 text positions 296 times in total with no text value changes.
- **Steady PTT** after the first 400 ms showed repeated 141-cell updates on all 31 non-2K builds. Five 2K builds updated only five positions each burst. The 2011 2K touched 197 distinct positions across the window. All 37 had zero text value changes in the steady half-second. PTT was applied without a changing RF source.
- **Cadence** was 96 simulated ms between successive burst starts on 36 builds. The 2011 2K had a more complex sequence, including 128 ms gaps. The June V3 example spent about 24 simulated ms between first and last text writes of each 141-cell burst. This spans guest work and scheduling. It is not a physical LCD bus duration or interrupt blackout.
- **SET** covered all 320 character and attribute locations on all builds. Moving the selection touched 80 text positions in every case. Only 22 or 27 text writes changed a code. No settled menu request caused a selected display write in the 37 tests.

## How the direction of copying was tested

We decoded each selected PMDIN store into an independent controller image, distinguished status from data reads using the address latch and compared against the simulator's LCD memory. After startup, the probe found the unique 320-character sequence in CPU1 RAM. It sampled that RAM at each changing display write and again at the next bus access.

Across the post-startup phases, all **49,985 character changes** and **1,443 attribute changes** had the previous mirror value at the LCD write and the new value by the next PMP access. Same-value writes cannot demonstrate ordering and were excluded from those counts. This tests the order of issued transactions. It cannot prove a physical controller accepted each byte.

The standby and menu responses matched the entire packed record on all builds. As a final test we toggled one bit at offsets 39 and 359 in virtual CPU1 RAM only, leaving the LCD unchanged. Every subsequent response differed from controller content at exactly those two record offsets (frame bytes 48 and 368). All 37 checksums were valid. This demonstrates that the serial screen comes from the CPU1 mirror, including its packed attributes. The test never touched EEPROM.

**Implication for SPE-dash.** A valid reply proves what CPU1 reported. It cannot establish physical display health. A stalled or failed display can in principle diverge from the software view. These endpoint tests do not establish that every possible request made during repaint returns an atomic snapshot.

## Reproduction and limits

Use the standalone repository and a private local package directory. The first two commands need a native toolchain. The JSON lines file stays local.

    python fast_blocks.py
    python experiments/render_trace.py PATH_TO_LIBRARY results.jsonl
    python experiments/render_report.py results.jsonl

The default PMP path supplies ready status. Time is sampled in half-millisecond simulation ticks. A text-write gap over 5 ms separates bursts. Each CSV row is a stimulus window, not necessarily one invocation. The text and attr columns count stores. Cells count distinct positions. Changed counts transitions. Old and by_next count successful ordering observations after locating the mirror. The artificial ram_only mismatch is expected. The synthetic single-antenna fixture may reject ANT. It does not establish antenna rendering behaviour with multiple routes. See the separate [timing model](../docs/LCD-PMP-37.md) for oscillator assumptions.

**Design consequence.** Keep the controller-assisted character path for stable patterns, skip unchanged data in both planes and batch contiguous changes when worthwhile. Preserve a separate legacy screen representation if remote software depends on the existing layout. A new graphical layout needs its own telemetry or rendering contract.
