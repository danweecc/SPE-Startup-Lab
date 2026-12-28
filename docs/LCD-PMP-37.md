# LCD bus and redraw costs across 37 PIC32 application pairs

The observed interface is **8-bit parallel**. CPU1 uses the PIC32 parallel master port (PMP) with separate read and write strobes. The commands, RAM organization and character uploads identify a T6963C-compatible protocol. A compatible replacement chip could have the same traffic. See the [Leader Time module, pin 19 discrepancy and timing limits](../hardware/LCD.md). The actual oscillator and scan rate remain unmeasured.

The supplied display schematic shows JP2 pins 11 through 18 carrying BD0 through BD7. Pin 5 is /BWR, pin 6 /BRD, pin 7 /DISPLAY and pin 8 BA0. The firmware uses addresses 4 for data and 5 for command/status, consistent with BA0 selecting the operation. Ground, contrast and backlight lines are separate. The schematic establishes wiring for the illustrated board. The software evidence spans 13 .pk2, 13 .pk3, four .pk4, six .pk1 and one .pk5. This excludes the earlier 1K-FA generation.

## What the firmware does

The register sequence is identical across all 37 stock pairs. Example program counters below are from 08_06_26_A_V3.pk2. The CPU uses word-sized stores to memory-mapped registers. The MODE16 field determines the external data width.

| CPU1 PC | Register | Value | Decoding |
|---|---|---|---|
| 0x9D0041CC | PMCON | 0x8F20 | Enabled, ADRMUX 01, low address multiplexed on PMD7..0 upstream |
| 0x9D0041D0 | PMMODE | 0x02D3 | Master 2, MODE16 clear, no PMP address increment, WAITB 3, WAITM 4, WAITE 3 |
| 0x9D0041D4 | PMAEN | 0x0001 | Low address latch function enabled |

CPU2 did not configure or transfer through these PMP registers in the tested phases. The PIC32 multiplexes the low address ahead of the data phase. The connector carries separate decoded controls and eight data signals. A parallel bus alone does not specify the controller command set.

The [Microchip PIC32MX PMP reference](https://ww1.microchip.com/downloads/en/DeviceDoc/DS-61128E.pdf#page=8) explains the width and wait fields. Figures 13-18 and 13-20 illustrate partially multiplexed read and write cycles. At the first LCD transfer OSCCON indicated a divider of two in each run. With the Lab's 72 MHz SYSCLK assumption this gives 36 MHz PBCLK. B, M and E are 4, 5 and 3 (read) or 4 (write) clocks. The model budgets 2B + M + E + 2 including address overhead, about 500 ns/read and 528 ns/write. These are estimates. A five-clock strobe is about 139 ns. The [Toshiba bus table](https://www.futurlec.com/Datasheet/LED/T6963C.pdf#page=31) lists an 80 ns minimum pulse and up to 150 ns read access. The pulse alone cannot establish a worst-case read margin. The model does not validate analog timing.

### Startup trace

| Transactions | Effect |
|---|---|
| 90, 84 | Display off, attribute mode |
| 42 with 0000, 43 with 0028 | Attribute home 0, 40 cells wide |
| 24 with 0000, 3200 C0 writes | Initialize first region |
| 40 with 0C80, 41 with 0028 | Text home 3200, 40 columns |
| 24 with 0C80, 3200 C0 writes | Initialize second region |
| 22 with 0003, A0, 9C | Character offset, cursor pattern and display enable |
| 21, 42, 40, 21, 9C | Cursor and home setup |
| 24 with 1C00, C0 stream | Upload custom glyphs |

Operands above are hexadecimal words, low byte first. The first custom glyph is code 0x80, so its address is 3 x 2048 + 128 x 8 = 0x1C00. All six .pk1 builds plus 14_10_15_A_15s.pk2 and 31_07_18_C_15s.pk2 uploaded **768 bytes (96 tiles)**. The other 29 uploaded **824 bytes (103 tiles)**. Later C0 activity can inflate a simple total. The report measures the actual addressed run.

Normal updates use 21 for cursor, 24 for address, C4 for single writes and C0 for incrementing writes. A common sequence uses three transfers for cursor positioning and five each for text and attribute. No B0 automatic write command appeared in these scenarios. This is evidence of hardware character rendering and manual positioning. It does not rule out additional command paths elsewhere.

### Timing and validation

The [Toshiba functional definition](https://www.futurlec.com/Datasheet/LED/T6963C.pdf#page=5) specifies 16 oscillator clocks per byte. Starting from the [frame formula](https://www.futurlec.com/Datasheet/LED/T6963C.pdf#page=7), a 40 by 8 configuration at an assumed 60 Hz gives 2.4576 MHz. The simulation charges one cycle per operand or command, rounds times up to ns, and models posted PMP reads, normal STA0/1 and automatic STA3 readiness. See [status checks](https://www.futurlec.com/Datasheet/LED/T6963C.pdf#page=9) and [Auto Write](https://www.futurlec.com/Datasheet/LED/T6963C.pdf#page=21). An early transfer is counted and ignored. The stress clock is deliberately slow.

| Stock run | Builds reaching standby | Writes to LCD bus | Busy status reads | Early writes |
|---|---:|---:|---:|---:|
| Legacy always-ready | 37 | 1,972,312 | N/A | N/A |
| 2.4576 MHz | 37 | 1,952,665 | 0 | 0 |
| 1 MHz stress | 37 | 1,903,485 | 6,893,115 | 0 |

The Lab schedules 2,500 foreground instructions per 0.5 ms. Timing within a slice is interpolated at basic-block granularity, with separate interrupt budgets. Stock polling overhead under this scheduler often exceeds an entire controller cycle. This is not a silicon throughput measurement. Stock issued two PMDIN reads per LCD write at nominal speed, matching the posted read pipeline. The stress run had 10,982,620 LCD status reads including busy responses.

Fixed windows covered boot, optional settling, serial status, serial LCD, BAND+, BAND-, antenna, PTT on/off and a SET command. Counts include background updates. The last command does not guarantee a menu transition. Nominal and always-ready runs had identical simplified character snapshots through the antenna checkpoint on all 37 builds. Only 10 complete streams matched byte for byte. At 100 ms into PTT, 16 of 37 character snapshots matched. After the last window 32 matched. Timing changes what is visible at a fixed deadline. These results do not establish eventual convergence or prove tearing.

### Rendering comparison

The benchmark feeds completed replacement CPU1 frames into a separate transfer harness. It unpacks the 1920-byte framebuffer into 2560 six-bit data bytes and compares final rendered pixels after every update. It includes positioning, commands, paired status polling, write time and final completion. It excludes host rendering time, initial mode setup, optical response, software scheduling gaps and scan synchronization. The [replacement graphical viewer](../c-lab/TILE-PANEL-37.md) now reads the active controller page. Its scheduled results include rendering and transfer delays.

| Update at 2.4576 MHz | Full bitmap C0 | Full bitmap Auto | Changed bitmap spans | Full tile map | Changed tiles |
|---|---:|---:|---:|---:|---:|
| 14.100 to 14.102 MHz | 38.566 ms | 19.309 ms | 1.528 ms | 2.447 ms | 0.211 ms |
| 14.102 to 7.100 MHz | 38.566 ms | 19.309 ms | 4.976 ms | 2.447 ms | 0.723 ms |
| Synthetic 12 x 24 digit, 1250 to 1251 | 38.566 ms | 19.309 ms | 0.949 ms | 2.447 ms | 0.158 ms |

The three CPU1 standby frames used 90 distinct nonblank tiles, preloaded once in 5.458 ms. All 37 replacement profiles had the same transfer counts for these transitions. The dictionary was computed across the known frames. A general implementation must handle overflow beyond 128 external tiles, reserve space for warnings, and avoid redefining visible glyphs. Use changed tiles for recurring text, meters and digits, then benchmark graphics fallback separately. Avoid clearing the visible screen first. The sender performs one status-pair attempt per service call with a timeout. The benchmark immediately reschedules it to measure transfer cost.

## Reproduction

From tools/startup-lab with the Lab dependencies, compiled native helper, replacement guests and a private library, use a fresh output folder. Local compressed traces contain vendor glyph data. Keep them private. A trace stores one port byte per transfer in its first half and the corresponding value in its second half.

~~~powershell
$env:SPE_FAST = 'native'
Remove-Item Env:SPE_LCD_HZ -ErrorAction SilentlyContinue
python simulator/lcd_bus_trace.py $fw "$d/reference.jsonl"
$env:SPE_LCD_HZ = '2457600'
python simulator/lcd_bus_trace.py $fw "$d/nominal.jsonl"
$env:SPE_LCD_HZ = '1000000'
python simulator/lcd_bus_trace.py $fw "$d/stress.jsonl"
Remove-Item Env:SPE_LCD_HZ
python experiments/lcd_bus_report.py $d
python simulator/lcd_render_bench.py "$d/render.csv" "$d/render-37.csv"
python -m unittest test_t6963 test_fast_blocks
~~~

For the stock panel, set SPE_FAST to native and SPE_LCD_HZ to 2457600 before running python panel.py. SPE_LCD_KIB selects 4, 8 (default), 16, 32 or 64 KiB with address wrapping. Leave SPE_LCD_HZ unset for the original fast path. The timed model covers the commands exercised here, custom glyphs, reverse video and selected graphics operations. It omits cursor overlay, blinking, full scan-line contention, optical response, auto-read, screen copy and unsupported commands. The internal ROM font remains an approximation.
