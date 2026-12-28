# Filter writes, RA7 and cooling feedback during TX

[Hardware index](README.md) · [Two-radio handover](PTT-OVERLAP.md) · [Expander transactions](rf-study/byte37.csv) · [Board traces](rf-study/temp37.csv)

## What generates the filter pulse?

All 37 stock pairs ran from a keyed 7.140 MHz checkpoint. We traced individual bytes delivered to the virtual expanders for a 0.5 ms PTT interruption and a step to 14.060 MHz. Times are 10 µs slice endpoints. Chip and register numbers in the data are decimal. The 2K uses the 0x21 decoder. These patterns are CPU1 writes to 0x22 GPIOA (register 0x12) on the 31 smaller units.

| Builds | Band change bytes, hex | Short release and re-key |
|---|---|---|
| 13 | A0 A0 20 20 | Current selection rewritten without a zero |
| 8 | 00 20 | 00 80 00 80 |
| 10 | 20 once or twice | Current selection rewritten without a zero |

The eight are September and December 2020 pk2 and pk3, March 2021 pk2, and April, May and July 2021 pk3. They explicitly write zero followed by a new or unchanged filter byte. On September 2020 pk2 at 590 and 640 µs, GPIOA went 80 → 00 → 80. GPIOB writes followed at 700 and 750 µs. A second pair occurred at 6.57 and 6.62 ms. These were separate writes to the same register. The short pulse cannot be explained by combining two half-written bytes in the viewer. The data do not establish physical contact movement. The 0xA0 intermediate value in the 13 newer builds is a simultaneous digital command to two groups.

## RA7 and protection

Fourteen builds drove RA7 high → low → high during both a re-key and an interband change. All 37 withdrew the bias request and changed the supply command on drive and combined SWR fault injections. None changed RA7 during either 1.5 s fault window. RA7 therefore cannot stand in for the general fault inhibit. No downstream load or polarity is established.

In the [separate-antenna SO2R trial](rf-study/split.csv) starting on input 1, all 14 dropped RA7 810 µs after PTT1 released with PTT2 held. Nine restored it at 257 ms. September 2022 pk2 restored it at 87 ms. March and April 2025 pk4 and both June 2026 Taurus builds restored it at 38.5 ms. In the June standard V3 pair, RF1 requested bias 218.5 ms before RA7 returned. The two controls are not interchangeable.

## Thermal and PWM observations

The same checkpoint was restored for each 3.6 s branch. One analog input changed from 75 to 160 counts. Capture flags were provided every 10 ms. Compare final output registers against the matched cool trace. Counts are neither temperature readings nor calibrated airflows.

| Stimulus | Result |
|---|---|
| CPU1 AN5 raised | CPU2 OC1 differed on 36 and OC2 on all 31 smaller builds. CPU1 RG13 ended high on 30. July 2018 pk2 was already high, leaving 29 observed rising transitions. |
| CPU2 AN0 raised | OC1 differed on all six 2K builds only. No OC2 endpoint difference. |
| CPU2 AN8 raised | No PWM endpoint difference. RF1 and RF0 changed on October 2017, both August 2020 and June 2026 2K builds. |
| Hot, all capture flags | All 37 ended with SPI type 07 low five bits 0x1F. |
| Hot, omit IC1 and IC2 | All 37 ended at 0x1C. |
| Hot, omit IC3 and IC4 | All 37 ended at 0x13. |

CPU2 RG13 stayed low here. It is distinct from CPU1 RG13. The PWM and status evidence supports thermal supervision. The specific fan groups, drivers and tach harness on smaller boards remain unresolved. Providing capture flags checks firmware logic without modeling the physical tach waveform.

Run `python simulator/board_events.py FW byte37.csv temp37.csv` from the project root with the native runtime and private firmware library. [Source](../simulator/board_events.py) · [Regression tests](../tests/test_overlap.py). This is an offline command study, with no real RF or hardware access.
