# CPU1 RAM, timing and keyed fault tests

Offline replacement firmware study. The tests use 37 profiles with 34 distinct package hashes. No original application was modified or installed. For the two processor diagrams see [architecture](../README.md#how-the-two-processors-work-together).

## What the linker reclaimed

[ELF section comparison](../hardware/ram-study/layout.csv) from AUTO Full with an identical linker address for every region. The pre-change guest was built at ebfca52. Commit 63a48d3 isolates the memory changes from the subsequent counter correction.

| Allocation | Before | After | Saved |
|---|---:|---:|---:|
| CPU1 UART1 diagnostic payload | 2,048 | 128 | 1,920 |
| Menu choice values | 768 | 192 | 576 |
| Pending SET changes | 640 | 320 | 320 |
| Transfer staging | 6,656 | 6,242 | 414 |
| LCD tile cache | 3,008 | 2,624 | 384 |
| **Total** | | | **3,614 bytes** |

The first three changes reduce BSS from 12,020 to 9,204 bytes. The immediately usable contiguous gap before the panel is now **2,828 bytes**. The remaining savings are at the ends of staging and tile storage. The stack probe region is unchanged at 2,496 bytes. Link-time limits guard panel, retained records, staging, local state and tiles.

* AUTO CPU1 does not enable UART1. Its independent diagnostic ring now holds 128 bytes. Revisit that choice before enabling a high-volume PORT service. Dashboard UART2 retains its 2,048-byte buffer. Both CPU2 CAT queues and the WATCH queue capacities are unchanged.
* Menu options are byte values. SET edits contain a 16-bit address and a byte value. A bounds failure rejects the complete edit list. ATU memory addresses retain their wider type.
* The transfer generator takes the maximum of the settings plus 36 bytes per slot and the sparse edit workspace. The largest layout uses 86 settings and 171 slots. Both banks and all six antennas still fit. A larger future layout must satisfy the linker limit.
* The tile cache uses one flag byte per glyph in place of four. Both graphic pages, the LCD shadow maps, live glyphs and in-flight transfer storage stay independent. Sharing those buffers would risk overwriting the visible or queued frame.

## Equivalence and tuning

The [paired replay](../hardware/ram-study/compare.csv) compares the original and compact AUTO builds on the same noisy 14.050 MHz load with the same processor seeds. All 37 matched on observed fault masks, commit count, pulse count, relay overlap count, flip count and digests of the EEPROM, LAB output and LCD RAM. This is an endpoint comparison on one fixture. A matching digest can also describe two empty streams.

The [settings sweep](../hardware/ram-study/fields.csv) covers 65,780 CAT cases and 296,214 SET cases including validation paths. The [journal sweep](../hardware/ram-study/journal.csv) exercised 506,155 programming prefixes, including 3,838 repeat interruptions. These are host tests of the C functions. No real EEPROM timing or electrical failure is implied.

The [first endurance run](../hardware/ram-study/endurance.csv) contains the 30 completed profiles. The other seven (0, 3, 15, 21, 22, 23, 31) tripped protection in **both** builds. Profile 0 changed from 14,050 to 14,051 kHz while the initial probe was still active. The earlier comparison canceled the search, removing the measurement window while detector energy was still present.

The revised AUTO pair keeps the original tuning frequency for an offset of at most 1 kHz during an inhibited counter-driven probe. The active selector, band and hold window must still match. The comparison stays anchored at the starting frequency so repeated changes cannot walk a tuning memory across the band. The raw counter remains observable. The comparator and detector protection limits have not changed. [Targeted tests](test_ram_tuning.py) also inject 14,054 and 7,100 kHz and require cancellation without a commit.

The [repeat run](../hardware/ram-study/retest.csv) uses opposite 30 ppm drift, temperature-dependent offset, randomized CAT frequencies and PTT durations with a repeatable seed, ATU, menus, serial traffic, LCD, heating, a deliberate fan stall and cold restart. A nonzero final CPU2 fault is expected. Each successful row requires a byte-for-byte EEPROM restart check. All 37 profiles completed four operating cycles each, for 148 cycles and 349.216 seconds of aggregate simulated operation. Multi-hour endurance remains untested.

A separate WATCH regression exposed an existing foreground stall during the readback of an individual tuning memory. WATCH now defers LCD composition when returning a transfer block. All seven transfer tests passed, including restore, readback and erasure of the final ATU slot.

## Shadow timing model

[Cycle estimator](cycle_model.py) · [RAM-only build](../hardware/ram-study/cycles.csv) · [Revised counter build](../hardware/ram-study/final-cycles.csv)

The estimator counts translated MIPS block lengths for 48 half-millisecond intervals during a menu save with CAT and LAB traffic. It tracks transfers to nonsequential blocks, SFR accesses, interrupt entries and instruction-fetch locality. Costs are configurable hypotheses. Defaults add two cycles per redirect, two per SFR access, six per interrupt entry and three per missed 16-byte instruction line in a 16-line LRU cache. The warm scenario charges no fetch waits. The cold sensitivity case charges every line visited by each translated block. These are scenario estimates, not measured extrema. Each column reports its own peak.

At nominal 72 MHz each interval has 36,000 cycles. On the revised image the CPU1 peak across profiles was 38,187–44,740 modeled cycles, with one over-budget slot in each trial. The largest was profile 25. Its warm estimate was 31,372 cycles. CPU2 had no modeled overrun. Mean CPU1 load was 17,313–17,780 modeled cycles per slot. The estimator observes execution without stalling the processors, so a passing functional test cannot rule out a real missed deadline. Cache configuration, instruction-specific penalties, bus contention and flash performance need measurement.

## Failure during keyed operation

[Recorded commands](../hardware/ram-study/keyed.csv) · [Fault injector](active_faults.py) · [RF path](../hardware/RF-ROUTING.md)

The RAM-only pair was brought to OPERATE with the supply ADC at the expected target. Input 1 PTT was held until both transfer commands were active, RF1 was low and the exciter inhibit mask released one input. Each case ran for 80 ms with 0.5 ms samples. Rail loss lasted 20 ms. No RF power was injected. The test observes digital commands with an assumed high-impedance reset state. It cannot establish analog bias, relay contact position, actual RF cessation or recovery under power.

| Event | First RF1 high | Both inhibit pins high | Transfer command at 80 ms |
|---|---:|---:|---:|
| CPU1 hang | 32 ms | 9 ms | 1 |
| CPU2 hang | 6.5–7.5 ms | 32 ms | 3 |
| CPU1 logic rail drop | 23 ms | 8–9 ms | 1 |
| CPU2 logic rail drop | 6.5–7.5 ms | 23 ms | 3 |
| CPU1 reset | 0.5 ms | 2.5 ms | 1 |
| CPU2 reset | 2.5 ms | 0.5 ms | 3 |
| SPI frames lost | 6.5–7.5 ms | 8–9 ms | 3 |
| Both comparator lines asserted | 0.5 ms | 1.5 ms | 0 |

Command bit 0 is expander 0x21 bit 7 and bit 1 is CPU1 RD6. Only the simultaneous warning test released both commands in this window (18.5 ms). An empty release time means release was not observed. All 296 cases ended with RF1 high, both transmitter inhibits asserted and unchanged EEPROM. The outstanding transfer commands are a reason to investigate recovery further. Blindly opening contacts before RF has stopped could create a separate problem.

## Repeat the checks

Use the [C lab environment](README.md) with the native emulator and LT-24064A1-603 LCD fixture. Save a copy of the older ELF directory before rebuilding. Write reports to a separate local directory to preserve baseline evidence.

```
python ram_layout.py OLD/cpu1graphic.elf build/cpu1graphic.elf layout.csv
python ram_compare.py OLD comparison.csv
python field_sweep.py fields.csv
python cycle_model.py cycles.csv
python active_faults.py keyed.csv
python init_soak.py endurance.csv --events --all
python -m unittest test_ram_tuning test_transfer
```

Use the RAM-only commit as the second build to reproduce the equivalence comparison. The counter correction intentionally changes seven outcomes. The [integration guide](INTEGRATION.md) includes the native journal harness.
