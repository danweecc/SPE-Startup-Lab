# Replacement CPU1 display and transfer timing

The graphical dashboard shows the active controller RAM. CPU1 keeps its packed reference image for pixel comparisons. Legacy text output remains separate. The [stock trace](../docs/LCD-PMP-37.md) describes the interface observed across 37 SPE images.

## Electrical and timing assumptions

The [Vishay 240H064J sheet](https://www.vishay.com/docs/37373/lcd240h064j.pdf#page=2) matches JP2 through pin 19. R78 pulls FS high for six dots per column. Eight parallel data wires carry each byte. The 240 x 64 monochrome panel therefore has 40 x 8 text cells. A packed frame occupies 1,920 bytes in CPU1. In six-dot mode the controller consumes 40 bytes per scanline or 2,560 bytes per graphics page. A text map is 320 bytes plus any changed glyphs.

The [RA6963 short sheet](https://www.raio.com.tw/data_raio/Datasheet/RA88%20Series/RA6963_Simple_DS_v14_Eng.pdf) identifies the controller family. The [full specification, p. 40, table 8-3](https://crystage.com/pdf2/RAiO/RA6963.pdf#page=40) gives these 5 V limits. C/D setup and hold are 100 and 10 ns minimum, data setup and hold 80 and 40 ns minimum, CE/RD/WR pulse 80 ns minimum, read access 150 ns maximum, output hold 10 to 50 ns.

At an assumed 36 MHz PBCLK, stock PMMODE 0x02D3 gives five middle clocks (139 ns). This meets pulse width but leaves the read sampling margin uncertain. Replacement PMMODE 0x02E3 gives seven clocks (194 ns). Estimated complete PMP cycles are 556 ns read and 584 ns write with multiplexing. Board decoding and signal delays remain unmeasured.

[Controller throughput, p. 10](https://crystage.com/pdf2/RAiO/RA6963.pdf#page=10) limits acceptance to one byte per 16 oscillator clocks. At the assumed 2.4576 MHz that is 153,600 bytes/s. Payload-only lower bounds are 2.08 ms per text map, 16.67 ms per graphics page and 6.67 ms per 128 new glyphs. Add addressing, command bytes, status checks, rendering and scheduling. The oscillator, controller marking and installed RAM remain unverified.

## Transfer design

* panel.c draws a line per foreground step. One complete source stays pinned during transfer. Superseded frames do not form a queue. Unchanged content generates no traffic.
* tiles.c plans ten cells per pass. It hashes six-by-eight patterns, compares all eight rows and protects visible and pending tiles. CPU1 uploads changed glyphs and inactive text runs. When 128 slots cannot accommodate the transition it constructs a hidden bitmap instead. Light and dark use the same pipeline.
* Assumed 8 KiB RAM layout in decimal bytes. Graphics homes 0 and 2560, text homes 5120 and 5440, reserved warning 6144, character RAM 7168 through 8191. Verify the physical RAM before considering this layout for a real board.
* Each foreground pump tries one command or operand, checks PMP BUSY and uses paired status reads for STA0/1 or STA3. Auto Write runs contain at most 32 data bytes. No LCD work runs in the protection ISR. A trip can abandon a transfer after the current block, switch to preloaded ROM text, then show a detailed fault. A stalled bus times out after 10 ms without progress during transfer. The viewer flags stale content until reset.
* panel_bus.py supplies simulated idle slots every 25 microseconds. The nominal cap is 40,000 bytes/s. The instruction profiler can lengthen slots. This is a scheduling approximation. Page flips protect RAM contents but do not synchronize to the physical scan.

## Verification

Run from c-lab with the local Startup Lab toolchain and firmware profiles installed. Use an existing output directory. Leave SPE_LCD_HZ unset for the comparison.

    python -c "from build import build; build(True)"
    python check_tiles.py results.csv
    python check_panel_limits.py .
    python check_viewer.py . --write
    python -m unittest test_irq test_return.ReturnTests.test_footer

The replacement pair passed all 37 profiles, with 14 checkpoints each. These exercises use one replacement firmware pair with different profile data. They do not reflash or modify SPE firmware. The matrix compares the decoded active page to the CPU1 image, checks each RAM store against visible memory and checks the virtual EEPROM write log. No early writes, visible overwrites, watchdog trips or EEPROM changes were recorded.

| Simulated event | Observed |
|---|---|
| Frequency change 14.100 to 14.102 MHz through frame commit | 56.5 ms (6), 59.5 ms (25), 91.5 ms (6) |
| Full inversion through frame commit | 138.5 to 141.5 ms |
| Injected backlight key to state change | 0.5 ms |
| Both CAT inputs updated | 9.5 to 10 ms |
| Simultaneous protection edges during Auto Write to warning page | 1 ms (36), 1.5 ms (1) |
| Protection cause and PA off observed | First 0.5 ms step |
| Peak profiled pump | 1,643 instructions |

Each 200 ms stress interval requests alternating LCD and status frames at 115200 baud every 20 ms while injecting CAT at 19200 baud on both ports every 10 ms. All ten replies completed within the interval per profile. Ten single protection pulses and a simultaneous pair were counted. The injected key timings exclude debounce and physical display response.

Profile 7 separately passed a 400 kHz oscillator test with busy responses, a permanently busy PMP and a permanently unready LCD. Both stalled cases retained CAT, serial replies and fault handling. The browser test exercised the antenna, ATU, power and calibration views. The emulator cannot establish optical redraw quality or physical recovery.
