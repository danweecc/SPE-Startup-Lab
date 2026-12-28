# How CPU1 drives the LCD

[Supply sequencing, watchdog evidence, SPI2 restart and meter rendering](RESET-SEQUENCE.md)

[How stock firmware renders the LCD](RENDERING.md) · [Cell update maps](render-map.svg) · [37-build redraw data](render-phases.csv)

[Hardware index](README.md) · [Shared LED latch](PANEL.md) · [Stock trace by build](stock-latch.csv)

## Wiring and bus cycles

On the 2K-FA drawings, follow CPU1 on page 18, the latch and transceiver on page 16, the control buffer on page 19 and JP2 on page 14. The schematic shows an 8-bit parallel interface. The observed controller protocol is T6963C-compatible. The reported module is the **Leader Time SRL LT-24064A1-603**. [Specification v1.2, pp. 4–6](https://leadertime.it/manuals/LT-24064A1-603%20FS_1.2.pdf#page=4) shows a 240 × 64 positive transflective FSTN panel, a SAP1024B controller, NT7086E drivers and LY62256 SRAM. The [SRAM specification](https://www.lyontek.com.tw/pdf/lp/LY62256-2.10.pdf) gives 32 KiB. These are module specifications. Matching traffic across 37 applications does not identify the fitted parts on each hardware series. The older [Vishay reference](https://www.vishay.com/docs/37373/lcd240h064j.pdf#page=2) was an interface comparison.

| CPU1 signal | Board path | LCD connector |
|---|---|---|
| RE0–RE7, PMD0–7 | U10 74HCT245, direction from /PMRD | BD0–7, pins 11–18 |
| RD4 pin 81, /PMWR | U13 74HCT244 | /BWR, pin 5 |
| RD5 pin 82, /PMRD | U13 74HCT244 | /BRD, pin 6 |
| RB15 pin 44, PMALL | U9 74HCT373 latch enable | Q0 → BA0 pin 8, Q1 → /DISPLAY pin 7 |
| RD1/OC2 and RD2/OC3 | Contrast network and illumination transistor | CONTR pin 4 and separate backlight circuit |
| R78, 1 kΩ pull-up | Pin 19 pulled high on the SPE drawing | See FS ambiguity below |

The PMP first drives an address on RE0–7. U9 holds that byte while U10 carries the payload over the same processor pins. BA0 selects data (0) or command/status (1). With /DISPLAY low, the read or write strobe performs the operation. With /DISPLAY high the latch still updates. Changing PMADDR alone prepares the next transaction.

### Font selection and connector differences

[Page 6](https://leadertime.it/manuals/LT-24064A1-603%20FS_1.2.pdf#page=6) and the outline on page 19 mark pin 19 NC. The block diagram on page 6 instead shows it connected to FS, with R14 (10 kΩ) and a J5/J6 strap, J5 shown closed to VDD. The SPE pull-up is consistent with high FS if this connection is fitted. The firmer evidence for six-dot mode is the observed 40-column stride across 240 pixels. That yields 40 × 8 character cells at 6 × 8 dots. It does not limit graphics to the built-in fonts.

The module lists reset on pin 10 and negative voltage output on 20. The 2K drawing leaves both open and routes the backlight separately. This is insufficient evidence of drop-in interchangeability. The two ROM charts on pages 10–11 also leave the fitted ROM variant open.

## Original MIPS routines

All 37 captures used PMCON 0x8F20, PMMODE 0x02D3 and PMAEN 1. In 08_06_26_A_V3.pk2 the CPU1 read helper starts at 0x9D004E28 and the write helper at 0x9D004E78. Addresses can move between builds. The observed instruction sequence from the first status load through the write loop matched across the catalogue after ignoring relocated operands.

1. Merge the control byte with the port number. Wait for PMMODE.BUSY to clear. Set PMADDR and check BUSY again.
2. Read PMDIN at 0x9D004E58 to launch the posted read. Wait for BUSY and read again at 0x9D004E6C. Return the second low byte.
3. Before a write, read port 5 and require both STA0 and STA1 (mask 3). The example loads a retry count of 255. Exhaustion skips the write. The separate PMP BUSY loops have no equivalent counter.
4. Merge the output shadow with port 4 or 5, wait for BUSY, set PMADDR, wait again and store the payload at 0x9D004EE4.

For example, FD read, FD read, FC write sends an operand in standby. Replace FC with FD for a command. A read pair at DF refreshes the SET lamp while the LCD is deselected. The traces show status reads and latch refreshes. They provide no evidence of reading pixels back from LCD RAM during these exercises.

## Screen memory and commands

The display is **240 × 64 monochrome**. The stock text plane has 40 columns and eight rows. The firmware can use attributes and programmable characters even though the module supports graphics.

| Hex command | Observed use |
|---|---|
| 90, 84 | Blank display and select attribute mode |
| 42, 43 | Set attribute home 0000 and width 0028 |
| 40, 41 | Set text home 0C80 and width 0028 |
| 24, C0 | Set pointer, then write and increment. Two initial runs of 3,200 bytes each |
| C4 | Write without incrementing the pointer |
| 22 | Select offset 3. Character 80 begins at 1C00 |
| 21, A0, 9C | Cursor position, cursor pattern, display enabled |

Word arguments travel low byte first. Eight builds uploaded 96 custom characters and 29 uploaded 103. All 37 used the same command set in the panel test. The stock routines did not use B0 Auto Write in these runs. See [addressed runs and build exceptions](../docs/LCD-PMP-37.md).

## Timing and replacement firmware

[Leader Time p. 8](https://leadertime.it/manuals/LT-24064A1-603%20FS_1.2.pdf#page=8) gives an 80 ns minimum strobe and 150 ns maximum read access. C/D needs 100 ns setup and 10 ns hold. Write data needs 80 ns setup and 40 ns hold. Read output hold is 10–50 ns. These figures describe the module connector. The 2.75 MHz maximum on p. 7 applies to the LCD driver shift clock, not the CPU bus or a measured internal instruction rate. At 36 MHz PBCLK the stock middle phase is about 139 ns. Board propagation and the sampling instant remain unknown. The replacement selects seven clocks (194 ns). At the assumed 2.4576 MHz LCD oscillator, 16 clocks per byte gives a payload ceiling of 153,600 bytes/s.

The [replacement driver](../c-lab/tiles.c) uses hidden pages, cached tiles and bounded Auto Write bursts. It checks STA3 in Auto Write and returns to STA0/1 after Auto Reset. A packed frame is 1,920 bytes, a six-dot graphics page 2,560 bytes and a text map 320 bytes. [Timing tests](../c-lab/TILE-PANEL-37.md) and [37 shared-bus runs](shared.csv) measure simulated frame completion. The replacement layout fits the conservative 8 KiB simulator default. For the reported module, use `LCD(ram_kib=32)` in [the timing model](../simulator/t6963.py) to test a 32 KiB address mask. Physical SRAM capacity alone does not establish how much RAM the controller decodes. Neither the oscillator nor the full-frame rate follows from the bus timing limits.

### SAP1024B simulation

Set `SPE_LCD_MODULE=LT-24064A1-603` together with `SPE_LCD_HZ=2457600` before creating the native stock pair to select the [module profile](../simulator/t6963.py). The profile defaults to a 32 KiB address mask. `SPE_LCD_KIB` overrides it. The original conservative profile remains the default.

The [SAP1024B datasheet, sections 6 and 9](https://www.orientdisplay.com/wp-content/uploads/2022/08/SAP1024B_V6_Sep_29_2005.pdf#page=11) describes a shift clock at half the oscillator rate and an eight-dot timing budget per character. At 40 columns by eight text rows, 2.4576 MHz therefore models a nominal 60 Hz scan. The actual module oscillator remains unknown. The assumed 16 oscillator clocks of busy time per accepted operation can be varied independently using `busy_clocks` in the Python model.

The emulator checks STA0/1 together in ordinary mode and returns STA2 for auto reads or STA3 for auto writes. The model implements C1/C3/C5 read addressing, B1 auto read, B2 reset, bit operations and address wrapping. The [37-build replay](p0-study/leader.csv) recorded 1,952,665 accepted writes and 3,905,330 polls with no early accesses. No busy reads occurred either, so the replay does not validate the chosen busy interval. The existing screen decoder and ROM font approximation remain in use. The [SAP1024B command specification, sections 18–19](https://www.ercankoclar.com/wp-content/uploads/2015/05/SAP1024B.pdf#page=37) defines E0 Screen Peek and E8 Screen Copy. The module profile implements combined pixel reads, aligned single-line copies, STA6 errors, external character RAM, cursor patterns and a selectable blink phase. It rejects copies in attribute mode and nonaligned line starts. The latter is a conservative choice. Copy time is estimated as 40 operations. Physical timing, blink rate, nonstandard geometries and exact ROM fonts remain unverified.

### Partial receive updates

The [latest row-group benchmark](RF1-RESET.md#display-scheduling) reduced frequency-only retune time to 44–48 ms. Earlier measurements follow for comparison.

### Updated refresh scheduling

The [new comparison](CONTACT-FEEDBACK.md#related-replacement-changes) supersedes the earlier end-to-end latency figures below. The modeled bus timings are unchanged.

### Rendering benchmarks

[Transfer tests](p0-study/render-all.csv) exercise three CPU1 frames per profile. The [harness](../simulator/lcd_render_bench.py) checks resulting pixels and services each transfer as soon as possible. These are modeled bus times in milliseconds at 2.4576 MHz, 16 busy clocks and replacement PMP read/write budgets of 556/584 ns.

| Strategy | First frame | 14.100 to 14.102 MHz | Change to 7.100 MHz |
|---|---:|---:|---:|
| Full bitmap, addressed bytes | 42.869 | 42.869 | 42.869 |
| Full bitmap, Auto Write | 21.463 | 21.463 | 21.463 |
| Changed bitmap spans | 17.405 | 1.698 | 5.531 |
| Full tile map | 2.719 | 2.719 | 2.719 |
| Changed tile spans | 3.020 | 0.234 | 0.803 |

Both tile methods need an additional 720-byte custom font preload costing 6.066 ms here. A full tile map wins on the initial frame because fragmented spans require more address changes. Only ten tile bytes changed on retune. The advantage depends on glyph reuse and available character RAM. [More oscillator and digit sweeps](p0-study/render.csv).

The [running replacement driver](p0-study/tiles.csv) passed 14 screen checks per profile, 518 total. Retune to visible page completion took 56.5–91.5 simulated ms, light/dark reversal 138.5–141.5 ms and selection of the preloaded alert page 1–1.5 ms. These measurements include application scheduling, composition and bounded transfer opportunities. Physical glass response is excluded.

To repeat, set the environment variables above, use the build environment in c-lab, add the current directory to PYTHONPATH, then run `python ../simulator/lcd_render_bench.py build/render.csv build/render-all.csv` and `python check_tiles.py build/tiles.csv`.

![Replacement standby, decoded from simulated LCD RAM](standby.png)

![Emergency page, decoded from simulated LCD RAM](warning.png)
