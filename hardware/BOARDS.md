# Virtual motherboards, fan PWM and band selection

> **Simulation limits.** The [hardware models](README.md#how-to-interpret-the-results) have not been validated on physical amplifiers. Use the estimates to test firmware behavior. They cannot establish calibration values or safe operating limits.

[Hardware guide](README.md) · [CPU pins](PINS.md) · [37-build results](board-builds.csv) · [Event log](board-events.csv) · [GPIO activity](gpio-activity.csv)

**The smaller amplifiers use a separate band output bank.** In the firmware studied, looking for two replacement GPIO pins for the 2K decoder misses the change in encoding. CPU1 sends a band pattern to address 0x22. CPU2 also has a second temperature-responsive PWM output, with direct evidence linking it to fan monitoring in later revisions.

These are offline observations of stock application pairs. The [2011 2K drawings](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf) supply the PIC32 wiring reference. The [older 1K comparison](#1k-taurus-and-the-older-1k-fa) covers analog functions. The smaller boards' loads, voltage levels, optocouplers and relay contact timing remain unverified. Do not use the inferred mappings to drive real hardware.

## What Startup Lab models

| Model | Builds | CPU1 band command | CPU2 PWM | Distinguishing observation |
|---|---:|---|---|---|
| 2K-FA | 6 | 0x21 B2–4 binary | OC1 shared | CPU2 AN3–5 rail inputs. 2011 uses IODIRB 00 instead of E0 |
| 1.3K-FA | 13 | 0x22 | OC1 and OC2 | 4 and 6 m share a code. 2015 uses OC2 for the synthetic tach drive |
| 1.5K-FA | 13 | 0x22 | OC1 and OC2 | Band key wraps from 6 to 160 m in this fixture |
| 1.5K Taurus | 4 | 0x22 | OC1 and OC2 | CPU1 RA6 follows MAX in all four power sweeps |
| 1K Taurus | 1 | 0x22 | OC1 and OC2 | June 2026 sample. No RA6 transition in this sweep |

The original 1K-FA is outside this study. The [profiles](../simulator/board_profiles.py) match both application hashes, then use a matching release name to resolve duplicate pairs. Unlabelled identical pairs can report both models. Unknown pairs remain unclassified. A profile describes the package being emulated, not the hardware series or factory options of a particular amplifier.

Open **I2C / filters** and step BAND+. Read the driven word and the decoded group together. The 2K model retains its opto fault controls. On the other boards the lab exposes 16 lines F0–F15 in the optional contact model, including upper-byte commands. The label requires both ports configured for output and an exact known word. The raw lines can show intermediate states. Contact delay, bounce and fan RPM remain illustrative. The board supply fixture synthesizes AN3–5 rails only for the 2K. CPU1 LCD PWM is separate from CPU2 fan PWM.

## Reconstructing the filter command

On the 2K, CPU1 0x21 B2–4 feed a 74HCT238 and optocouplers on the [reference filter board](RELAYS.md). Codes 0 through 6 selected 6, 10/12/15, 17/20, 30, 40/60, 80 and 160 m respectively. On all 31 smaller builds the same B2 and B3 are inputs, B4 is an output that stayed low, and both ports of 0x22 are outputs. The logical chain is CPU1 band choice → I²C 0x22 → ten group lines plus a 60 m qualifier → unknown driver and switching network. This does not establish ten separate physical filters or exclude downstream combining.

| 0x22 pin | Mask | Settled selection |
|---|---|---|
| A0 | 0001 | 6 m, also 4 m on 1.3K |
| A1 | 0002 | 10 m |
| A2 | 0004 | 12 m |
| A3 | 0008 | 15 m |
| A4 | 0010 | 17 m |
| A5 | 0020 | 20 m |
| A6 | 0040 | 30 m |
| A7 | 0080 | 40 m, also set on 60 m |
| B0 | 0100 | 80 m |
| B1 | 0200 | 160 m |
| B2, B3, B4, B5, B6 | 0400, 0800, 1000, 2000, 4000 | Individually low throughout the main sweep. Loads unknown |
| B7 | 8000 | 60 m qualifier. The complete word is 8080 |

Words are hexadecimal B:A, with A in the low byte. 0x22 is a seven-bit address. The OR of the observed words was 83FF on every smaller build.

### Selection versus transient writes

The 30 → 20 m change began at 0040. Eight builds wrote 0000 then 0020, ten went straight to 0020, and thirteen wrote 0060 then 0020. That last intermediate state requests two groups at once. This is measured at bus transaction boundaries. It cannot prove physical contact overlap or RF safety. Never treat an arbitrary multi-bit value as a settled band.

* **ANT and PTT.** ANT 1 → 2 → 1 was verified from the LCD on all 31. Eight builds briefly cleared and reissued the current group on antenna changes and on PTT assertion and release. These were September and December 2020 on both models, March 2021 on 1.3K, and April, May and July 2021 on 1.5K. No independent antenna or transmit bit appeared. Switching INPUT also recalled a different band in this fixture.
* **POWER, OPERATE and protection.** No changed 0x22 word during the three POWER presses, OPERATE selection or drive-trip injection. Some writes occurred on release. The fault test covers the injected input and observation window only.
* **ATU.** A second fresh rig keyed a 7.140 MHz tuning request for 1.55 simulated seconds. The 31 smaller builds produced 22–26 successive L/C and placement states including the initial sample. The band word stayed at 0080 on 23 builds. The other eight showed 0000 → 0080 twice. No additional tuning bit appeared. The detector input was fixed, so this test says nothing about match quality.

## CPU2 RD1 / OC2, reference pin 76

**The evidence favours a second fan group.** All 31 smaller builds set OC1CON and OC2CON to 800E and use Timer 3 for PWM. PR3 was 899 in the 2015 and 2018 1.3K and 2019 1.5K builds, and 449 on the other 28. All six 2K builds used PR3 1439 with OC2 disabled. The old CPU2 display label OC3 was incorrect for register 0x1F803220.

1. In the June 2026 V3 1.3K peer, setters at application offsets +3CC0 and +3D28 write OC1RS and OC2RS. The latter scales a percentage by 449/100 with integer truncation. The OC2 store is at +3D7C. The calls at +525C and +57EC include a high-demand path and the running update.
2. The high-demand calls store the corresponding command halfwords at GP−7F4C and GP−7F46. The IC1 and IC2 handlers load the first, IC3 and IC4 the second, at +1AE4, +1B88, +1C2C and +1CD0. The interrupt flag clear masks are 20, 200, 2000 and 20000 hex. These handlers test demand before refreshing their monitoring state.
3. The same two-store/four-load association was verified independently by offset in 13 packages from 2023 onward. See IC12_IC34 in the results. The remaining 18 smaller builds lack that signature. Their fan grouping is inferred from the paired setters and thermal response. The 2015 profile uses OC2 for both groups because only that output responded in the heat experiment.
4. With CPU1 AN5 changing 75 → 160 → 75, OC2RS rose and returned on every smaller build. For June V3 it was 4 → 188 → 4 in this run. Separate 1.5-second CPU2 AN0 and AN8 steps to 160 left OC2 at baseline. These are raw ADC stimuli and compare counts, not temperatures or calibrated duty percentages. Transient values depend on when the sample is taken.

The tachometer link is stronger evidence than a thermal correlation alone. It does not identify a particular fan connector or rule out a buffer or another load sharing RD1. No independent PSU voltage command was identified on this pin.

## Which GPIO outputs look active?

**Follow-up** [Keyed transitions, RG13 thermal ramps and RA6 writer sites](ROUTING.md) extend this standby survey. Another 12 builds asserted RG13 after entering OPERATE. CPU2 AUX and PORT are decoded in the same report.

The [per-build file](gpio-activity.csv) separates startup direction settings from writes after settling. A high or low entry means firmware commanded that level with the pin configured as an output. Whole-port writes can repeat unchanged levels. A peripheral can also override the GPIO latch.

* CPU1 RG13 was driven both ways in 18 smaller builds. High writes clustered in the AN5 heat step and early cooling. It is a thermal-control candidate.
* CPU1 RA6 switched on the four 1.5K Taurus builds. The sequence MID → MAX → MID gave low → high → low. This suggests a power-mode output. The load could be a control circuit or an indicator.
* CPU1 RA7 changed in 14 smaller builds around PTT and sometimes POWER. RF0 changed in eight. RG14 changed in 09_03_21_A.pk2 in this run. A separate [interband experiment](../c-lab/BIAS-37.md) found RG14 activity on a different build. A missing transition on one path cannot establish a spare pin.
* On the smaller CPU2s, only RB14, RB15 and RF0 had both latch levels after settling. Additional outputs including RB3–5 showed no comparable switching. Treat the many direction-only or constant pads as initialization candidates. They are unsafe to repurpose without board evidence.

## Reproduce offline

Run from the lab directory with native execution available and the private package library supplied locally.

    python experiments/board_survey.py PATH_TO_LIBRARY board.jsonl
    python experiments/board_report.py board.jsonl
    python tests/test_board_profiles.py

The first two commands run the stock pairs and generate the CSVs. The last command replays 481 measured band observations without firmware. The main sweep records 13 band steps per build, two antenna selections, both inputs, power, tune and cancel requests, transmit, receive, thermal stimuli and a drive fault. Each stage lists its final words and every changed 0x22 word in order. Blank change fields mean no observed change. The separate active tuning trial appears in atu_samples and atu22. The GPIO survey uses the output directions in [io.jsonl](io.jsonl). Results cover these fixtures and builds, not every possible service mode or board option.

## 1K Taurus and the older 1K-FA

For the June 2026 1K Taurus (`08_06_26_A_T.pk5`), use the same-date 1.5K Taurus as the starting point for processor I/O. Use the [second-series 1K-FA drawings](https://ok1hra.nagano.cz/Expert_Schematic_diagramsII.pdf) to identify candidate analog functions. Those drawings predate the Taurus controller. A shared function does not establish the same components, polarity, voltage range or calibration.

| Older 1K-FA drawing (PDF page) | Evidence from the Taurus firmware | What remains open |
|---|---|---|
| Analog interface, p. 13. Separate input power, reflected power, current, voltage and temperature conditioning. Comparator circuitry includes overdrive and PA protection. | Stock CPU1 sampled AN0 through AN5 and AN8. CPU2 sampled AN0 through AN2 and AN8. The [pin comparison](PINS.md) lists CPU1 RA14 and RA15 as inputs. | Trace the comparator outputs to the Taurus board before equating them with the 2K drive and SWR protection lines. The ADC channel list alone cannot establish detector scaling. |
| Analog interface, p. 13. Two ALC routes, bias control and digital potentiometer. | Both June Taurus programs write CPU1 RB9 high in boot, operate and release. The matching standard 1.3K and 1.5K traces show only a boot write low. A [bias withdrawal helper](SWITCH-AUDIT.md) also writes RB9. | The load on RB9 (pin 33) is unknown. Keep it separate from RF1 in the model. |
| Frequency counter, p. 14. U37 feeds logic with separate /CONT and gated FREQ paths through the pulse detector and U35 counter stages. | CPU1 RD0 is an output across the smaller builds. The 2K drawing labels it /GATE. | Verify the Taurus prescaler and signal routing independently. The older schematic alone cannot settle the division ratio. |
| Fan controls, pp. 8 and 12. FAN_H and FAN_L appear on the earlier controller. | The 1K Taurus has two PWM channels and uses CPU1 expander 0x22 for band commands, like the other smaller PIC32 models. | Fan wiring, power drivers and physical filter contacts need independent confirmation. |

### How close are the two Taurus programs?

The [paired controller audit](TAURUS-BOARD.md) compares register writes, CPU1 direct calls, CPU2 binaries, GPIO activity and eight identity trials.

Filter [I/O coverage](io-coverage.csv) to June 2026 stock rows with a nonempty `stock_phases` field. Group by CPU, resource type and resource, including the recorded level. Both Taurus packages give the same 724 distinct combinations. Splitting the phase list also gives identical sets of 2,280 combinations including phase. These are coverage counts across boot, antenna, CAT, operate, PTT, release and drive trip. They do not count physical wires or compare event order and timing.

The separate [GPIO sweep](gpio-activity.csv) distinguishes the models. CPU1 RA6 changed level in the 1.5K Taurus power sweep and stayed low on the 1K Taurus. Preserve that distinction when testing power selection. The [board tests](board-builds.csv) also show matching OC2 responses and band codes in the selected cases. No physical Taurus schematic or bench validation was used for these assignments.
