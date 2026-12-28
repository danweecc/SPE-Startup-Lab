# Buttons, indicators and sound

[Hardware index](README.md) · [LCD bus](LCD.md) · [Stock results](stock-latch.csv) · [Replacement checks](lamps.csv)

## Keyboard

Pages 18 and 36 of the 2K-FA drawings show four active-low columns driven by RD10–13 and five pulled-up rows read on RB10–14. ON has a separate T_ON path. Across all 37 packages the scanner lookup table gave the following column indices and five-bit row values. Numbers in parentheses are decimal key IDs.

| Column index | 30 | 29 | 27 | 23 | 15 |
|---|---|---|---|---|---|
| 0 | INPUT (1) | BAND− (2) | BAND+ (3) | ANT (4) | — |
| 1 | L− (5) | L+ (6) | C− (7) | C+ (8) | TUNE (9) |
| 2 | OFF (10) | — | POWER (11) | DISPLAY (12) | OPERATE (13) |
| 3 | CAT (14) | ◀ (15) | ▶ (16) | — | SET (17) |

Use the [key study](../docs/KEYS.md), [long presses](../docs/LONG-PRESSES.md) and [startup keys](../docs/POWER-UP-KEYS.md) for context. A virtual serial key and a physical hold can produce different results. OFF and SAVE can persist changes. Some service operations leave persistent flags. See [undocumented functions](../docs/UNDOCUMENTED.md) before experimenting.

## U9 output byte

CPU1 multiplexes these outputs on the PMP address. The five indicators use active-low requests. The common address with power held, LCD deselected and indicators off is FF. For a data transfer clear the bottom two bits. For command/status set bit 0 and clear bit 1.

| Bit | Signal | Indication or purpose | Example address during refresh |
|---|---|---|---|
| 0 | BA0 | Command/data selection | FC data, FD command |
| 1 | /DISPLAY | Low selects LCD | FF deselected |
| 2 | ON_ALIM | Supply wake path through U13 and diode network | FA at initial access, FF while held |
| 3 | /LED_TX_A | TX request to analogue gate on page 15 | F7 bypass request, E7 with OP |
| 4 | /OP | OPERATE | EF |
| 5 | /SET | Setup | DF |
| 6 | /TUNE | ATU armed or tuning | BF |
| 7 | /AL | Alarm | 7F |

The indicator board on page 32 connects TUNE (yellow), SET (green) and AL (red) through individual 270 Ω resistors to +5 V. On page 15 the TX signal passes through an analogue switch. The dashboard therefore labels the requested state **TX REQ**. It cannot determine optical output or confirm that the PA is passing RF.

## What the original applications did

Two independent runs per build used disposable synthetic EEPROM. The first pressed SET, DISPLAY, TUNE twice and OPERATE, asserted PTT1, injected a drive trip and released PTT. The second applied PTT1 in standby and released it before an OFF exercise. Times are simulated, with the address recorded at PMDIN access. See [per-build events](stock-latch.csv) for ordering and brief intermediate states.

- All 37 asserted SET, OPERATE and TX with OPERATE. DISPLAY cleared SET. TUNE asserted in 36 runs. The 2011 2K image 17_05_11_A.pk1 did not show that transition under this stimulus.
- In standby, 23 asserted the digital TX request. Fourteen left it high. The 14 profiles include the newer V3 images and Taurus variants. Use the filename table when selecting behaviour.
- The drive scenario reached AL in 33 runs. In 22, TX cleared first, followed by 6F and 7F. In 11, the sequence included 67, 77 and 7F. Five of the latter subsequently returned to FF during observation. The September D and December C 2020 revisions of both .pk2 and .pk3 did not assert AL in this trial. This does not establish absence of protection.

## Replacement firmware

[CPU1](../c-lab/hal.c) maintains an active-low output shadow, preserves ON_ALIM during display traffic and performs a deselected bus read when the lamps change. The foreground owns the shadow. Interrupts request changes through operating state. The [PMP model](../c-lab/panel_bus.py) commits outputs on a bus access. The LCD reply and dashboard consume the same five lamp bits. Bits 0–2 are outside the lamp field.

The replacement follows the standby split. It indicates its own active search and latched faults, including where stock did not enter those states. It does not recreate every intermediate alarm transition, analogue TX gating or the physical shutdown circuit. [Regression tests](../c-lab/check_lamps.py) cover the five outputs and SET in the serial LCD response. A passing row describes those checks, not complete equivalence.

## Buzzer

CPU1 RD3/OC4, pin 78, drives Q8 on page 18. The June V3 Timer 2 setup yields about 2 kHz at the assumed clock. [Trace and audio](../docs/MOTHERBOARD.md) describe the original behaviour. The [replacement tone service](../c-lab/unified.c) uses timed foreground states for an optional 2.4 kHz, 25 ms key click and a separate alarm pattern, leaving interrupts free.

## Repeat offline

From the repository root, with the stock package directory supplied locally and the C toolchain installed, run these commands in a shell. Use an empty working copy for generated output. The optional native accelerator is required for the stock trace.

    python fast_blocks.py
    python experiments/latch_trace.py PATH_TO_LIBRARY panel.jsonl
    python experiments/latch_trace.py PATH_TO_LIBRARY power.jsonl --power
    cd c-lab
    python check_lamps.py ../panel.jsonl ../power.jsonl lamps.csv
