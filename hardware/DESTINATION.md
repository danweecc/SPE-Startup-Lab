# Retained switching destinations and stale filters

**[Manual ATU SAVE persisted stale L/C values on 13 builds](STALE-SAVE.md).** Correctly seeding the 1K Taurus record adds one case to the earlier 12. Cold boots confirmed the overwrite. The matched automatic search produced the same result in both timing cases.

[80 and 250 ms switching, lost ATU requests, queue capacity and 2K filter model](SWITCH-PERIOD.md)

[CPU1 lost band request, filter response and replacement readback](FILTER-REQUEST.md)

[Hardware index](README.md) · [Stock issues](STOCK-FIRMWARE-ISSUES.md) · [RF isolation](ISOLATION.md) · [Replacement policy](NO-ACK.md)

**In 13 of 37 original application pairs, the CPU1 tuning row advanced to 3.600 MHz while the filter command stayed at 14.060 MHz.** This is a suspected firmware issue observed under synthetic inputs. Relay contacts, actual RF and the behaviour of a real exciter were not measured. Do not reproduce these keyed transitions on hardware.

## What the second frequency changes

Start on 7.140 MHz with PTT1 asserted and CAT off. Request 14.060 MHz. Change the simulated counter to 3.600 MHz at different times relative to the first observed route change in the control. Compare with a separate direct 7.140 → 3.600 run on the same build. All 259 trials had the requested RAM row 800 ms after the second change.

| Second change relative to first control output | Filter matched direct run | Filter still on previous destination |
|---|---:|---:|
| −10 ms | 24 | 13 |
| +100 µs | 24 | 13 |
| +25, +50, +100, +200 and +400 ms | 37 at each delay | 0 |

The two early offsets affected the same builds. A follow-up study bracketed the transition at +6.0 to +6.1 ms for this checkpoint. The +25 ms point is **not a recommended switching delay**.

| Family | Affected | Packages with the mismatch |
|---|---:|---|
| 2K-FA pk1 | 0/6 | None observed |
| 1.3K-FA pk2 | 5/13 | 19_09_23_A_V3, 26_07_24_A_V3, 22_10_24_A_V3, 15_04_26_A_V3, 08_06_26_A_V3 |
| 1.5K-FA pk3 | 3/13 | 24_01_24_A_V3, 29_07_25_A_V3, 08_06_26_A_V3 |
| 1.5K Taurus pk4 | 4/4 | 02_05_24_A_T, 28_03_25_A_T, 29_04_25_A_T, 08_06_26_A_T |
| 1K Taurus pk5 | 1/1 | 08_06_26_A_T |

The original 1K-FA is outside this collection. For the +100 µs case, an independent run without memory hooks compared L, C, capacitor placement, filter and antenna together. The 13 old routes matched the direct 14.060 control at 850, 1500 and 3000 ms from the initial step. At 3000 ms all 13 had RF1 low, KIN and KOUT high and RA7 high. Removing PTT and drive at 3000 ms left the same routes at 3500 ms. After restoring PTT and drive at 3500 ms, all 37 matched the 3.600 control at 4500 ms. This establishes recovery by the sample time only. The synthetic detector inputs do not respond to a wrong filter as a physical load might.

[Offset sweep](bounds-study/destination-offset.csv) · [Long replay](bounds-study/destination-long.csv) · [Per-build control and intervention results](bounds-study/destination.csv)

## How the first destination survives loss

The paired replay covered 37 interband paths and 36 adjacent-row paths to 7.160 MHz. The 1K Taurus had no distinct adjacent output in this fixture. Seven cases per path gave 511 trials. In separate runs 10 ms before the first control command we removed pickup and AN4, returned to 7.140, changed to 21.200, or started a sequence of further changes. In all four sets of 73 the first command time, row and commanded route matched control. At that command the measured frequency was already zero or exactly the new frequency in 63 of 73 per set. Ten held intermediate counts.

CPU1 had written the row 10–152 ms before the first command, at or before the loss event within 100 µs sampling precision. All 73 retained that row through 850 ms in the loss case. A subsequent read of the new row was logged in 63 paths, including 61 where the frequency was already zero. Five pk1 builds on both paths had no such observed read. A register copy or a separate cached field remains possible. Repeated identical reads at the same PC are suppressed. The traces show early commitment of state, without establishing that the later read itself caused the first command.

* On 09_11_21_B_V3.pk2, the measured kHz word is at RAM offset 0x3B4, band at 0x161B and row at 0x161C. At 183 ms the comparison at +0x16DB4 read row 80. Stores at +0x16E44 and +0x16E50 copied band and row 81 from the selected record. The first route command was at 201.3 ms. The read at +0xBCC4 followed at 201.4 ms.
* On 08_06_26_A_V3.pk2, the corresponding offsets are 0x3D0, 0x163C and 0x163E. In the +100 µs trial the stores at +0x174A0 and +0x174AC selected band 4 and row 94 at 89.5 ms. RF1 rose and RA7 fell. CPU2 RF0 rose at 90.1 ms. P0 changed at 213.2 ms. Expander 0x22 went from 0x80 to 0xA0 at 241.5 ms, then 0x20 at 262 ms. The stimulus had changed at 241.6 ms. At 262.7 ms +0xBD04 still read row 94 with 3600 in the frequency word. At 332.5 ms the same stores selected band 1 and row 31. The filter remained 0x20 instead of 0x100. RF1 fell at 334.5 ms, RA7 rose at 339.5 ms and RF0 fell at 434.1 ms.

PCs are offsets from 0x9D000000. Times are slice endpoints. The [joined map](bounds-study/destination-map.csv) combines **loss** RAM events with **mid** pin observations at the same control time. Each signal has its first transition and its next transition strictly after the command. Blank cells mean unobserved. See [RAM accesses](bounds-study/destination-ram.csv) and [pin transitions](bounds-study/destination-io.csv).

## Can another output or a detector prove isolation?

For the 37 interband first commands RF1 was high on 21, RF0 high on 19, KIN low on 12 and KOUT low on three. RA7 changed during 14 of the 37 mid trials. The ALC GPIO pair read 2 at every first command. This does not establish analog suppression. Changed expander bits in these 73 mid traces stayed within 0x20 bits 0–9, 0x21 bits 0–9 plus bits 10–12 on pk1, and 0x22 bits 0–8 on smaller models. These cover C, L, KOUT, capacitor placement and filter selection. No additional common inhibit appeared in the sampled outputs. Short pulses, other paths and board-specific analog functions remain open. See [individual byte writes](BOARD-EVENTS.md).

The [passive sweep](bounds-study/destination-passive.csv) couples the [2K small-signal model](ALC-FEEDTHROUGH.md) to the simulated forward detectors. Assume 8 W available drive, 6 Ω input, three output loads, seven frequencies, and four hypothetical coupling cases. Assume all delivered power reaches both meters with zero reflection. At 7.140 MHz and 12 Ω output, capacitive coupling alone produced 0.071 mW, while assumed turns ratios 0.25, 0.5 and 1 gave 34.6, 121.9 and 313.6 mW. The corresponding AN0 codes after 10 ms were 0, 1, 2 and 5.

Across 84 illustrative combinations, 28 gave zero on both forward channels after 10 ms despite positive calculated power. After a 90 W precharge all 84 gave the same AN0 code as the zero-power control at 1 ms. A disconnected downstream path would provide even less evidence about upstream RF. These uncalibrated examples establish a limitation of the model. They supply no measured isolation figure or safe switching threshold for any amplifier.

## Replacement CPU1

AUTO stages a 60-byte volatile plan with generation, phase, creation time, frequency, route context and key, row, band, filter, antenna, L, C, placement, bank and power level. A valid matching plan is required to progress. Losing pickup can suspend a plan without authorizing movement. Expired or cancelled plans have phase zero even if old bytes remain. A new target must qualify again. Already issued commands cannot be undone. During an inhibited request a different counter target needs two consistent gates. This prevents a partial final gate after 50.5 MHz from substituting a spurious 28.406 MHz target.

[148 paired replacement trials](bounds-study/plans.csv) used all 37 profiles. Each direct Icom CAT request used eight expander writes on the 2K and ten on the smaller boards. A 14.060 → 21.200 → 7.140 sequence used three generations and 12 or 16 writes respectively, all during movement, and recovered the direct fixture L=17, C=293. In separate pickup tests the carrier ended or changed to 14.060 after 72 ms. Loss cancelled without fault. Continued RF produced the existing 100 ms protection timeout. Both cases made zero expander writes. EEPROM stayed identical and no transfer or PA enable was observed in these fixtures.

## Reproduction

From c-lab with the simulator environment configured, use the matching stock-pickup and IC1 evidence and a private package directory for the first three commands. The plans harness needs the compiled AUTO graphics pair. The final two commands need no vendor packages.

~~~text
python destination.py <firmware-directory>
python destination_long.py <firmware-directory>
python destination_offset.py <firmware-directory>
python plans.py
python destination_evidence.py
python -m unittest test_destination
~~~
