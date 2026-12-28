# Hardware evidence by function

[Pin-by-pin comparison](PINS.md) · [Per-build pin observations](wiring.csv) · [Board profiles](BOARDS.md) · [SPI control tests](SPI-ARBITRATION.md)

[One row per firmware build](signals.csv) joins the PWM and capture sites, filter bank, release caller, normal queue delay, discarded messages, CPU2 report types, selector mismatches in 102 trials per build and responses to the replay and AN8 tests. Blank sites mean no matching site was identified. Response columns use 1 for a change or warning and 0 for no observed response. Regenerate with `python simulator/signal_matrix.py hardware/signals.csv`.

Use the pin tables to locate pads and this table to decide what can be inferred from a trace. The physical reference is the 2011 2K drawing. The smaller group comprises 13 1.3K, 13 1.5K, four 1.5K Taurus and one 1K Taurus application pair. The original 1K is outside this matrix. A firmware-driven output and the voltage at a downstream device require different evidence.

| Resource | 2K-FA (6) | Smaller models (31) | Confidence and remaining gap |
|---|---|---|---|
| CPU2 RF12 / RD14, CPU1 RD7 | PTT1 / PTT2 and input selection | Same observed logic | [PTT trials](PTT-OVERLAP.md) confirm software ownership. Connector wiring on smaller units inferred. |
| CPU2 RB14/15 | Two inhibit paths | Same masks, four 2020 exceptions in OPERATE | [Release tests](SPI-ARBITRATION.md) measure commands. Cable and radio response unverified. |
| CPU1 RF1, RD6, 0x21 A7 | Bias request, input switching, K_OUT reference | Matching command roles inferred | [Contact study](CONTACT-EXPOSURE.md) cannot establish RF extinction or actual contact closure. |
| CPU2 RF0, RG0/1 | RF0 follows OPERATE, RG pair responds to power | Opposite RF0 polarity, no RG pair change in bit-4 trial | [Supply](SUPPLY.md) and [replay](SPI-ARBITRATION.md). Actual voltages require independent evidence. |
| CPU1 RA7 | No smaller-board assignment assumed | 14 builds show conditional activity | [Event trace](BOARD-EVENTS.md). Physical destination unresolved. |
| CPU1 expanders | 0x20/21, band decoder at 0x21 B2–4 | Band output at 0x22 | [Board tables](BOARDS.md) identify writes. Exact downstream contacts on smaller units remain inferred. |
| CPU2 0x21 | AUX bands, enables, relay and PORT bits | Consistent routing changes | [Expander map](ROUTING.md) and bit-flip tests. External routing circuit unverified outside 2K. |
| CPU2 OC1, OC2 and IC1–4 | OC1 shared | Two PWM channels, capture qualification varies | [Fan evidence](BOARDS.md) supports thermal control. Individual fan placement and tach scaling unresolved. |
| CPU1 AN8 | PD1_PEP, including gain display | Conversion observed | [Detector study](ANALOG.md). Smaller-model consumers unresolved. |
| CPU2 AN0, AN8 | Type 01 carries both. Four later AN8 warning paths | No type 01 here | [Isolation test](SPI-ARBITRATION.md). TMP3 location and physical calibration unresolved. |
| CPU2 AN1/2 and auxiliary fields | Type 02, additional 01/03/04 reports | Type 02, type 04 on two early builds | [Port study](PORTS.md). Do not assign a common meaning to 04. |
| SPI 23/30 and 10 | Status, release and PTT | Same fields, release sender absent in four | [Arbitration trace](SPI-ARBITRATION.md). A selected input can diverge from inhibit. |
| SPI 21/22, 32 and 05/06 | CAT setup, power table and frequency reports | Same roles, producer grouping varies | [Protocol](../docs/SPI2.md). Separate updates can be different ages. Stale effects on individual radios remain unmeasured. |
| SPI 07 | Fan and remote feedback | Same report family | [Shutdown arming](ARMING.md). A reported signal need not represent the instantaneous external level. |

The [37-build queue table](rf-study/queue2.csv) lists the actual message producers and delay bounds for this workload. The [board table](board-builds.csv) separates firmware revisions within each model.
