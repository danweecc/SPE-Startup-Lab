# What changed in SPE calibration, CAT and protection?

> **Reading the numbers.** Firmware constants describe internal comparisons. The hardware models have not been validated against physical units. Simulated levels, thresholds and delays are indicative and should only be used for firmware testing. [How to interpret the results](../hardware/README.md#how-to-interpret-the-results)

**Earlier 1.5K-FA release.** [February versus July 2019](PK3-2019.md) adds a separate stock comparison. The February build waits longer before reacting to drive and SWR fault inputs. July changes Icom message handling and makes drive timing depend on COMBINER.

[Dated revision notes](#calibration-by-family) | [Calibration table for 38 packages](history-timeline.md) | [632 individual changes and additions](../evidence/history-changes.csv) | [Inventory and hashes](../evidence/firmware-index-37.csv)

## Thermal derating by revision

[All 37 packages in date order by family](../evidence/thermal-history.csv) match the earlier guard survey for the trip byte. Values are internal comparisons in the order MID cap / LOW cap / trip / clear. They can differ from the displayed temperature through sampling, thresholds and sensor lag.

| Family | Available dates | Comparison values |
|---|---|---|
| 2K | 2011, then 2016 onward | 73/75/77/70, then 75/77/79/70 |
| 1.3K | 2015 and 2018 | 75/77/79/70 |
| 1.3K | Sep 2020 to Mar 2021 | 105/106/107/100 |
| 1.3K | Nov 2021 B and C | 88/89/90/85 |
| 1.3K | Sep 2022 onward | 75/76/77/72 |
| 1.5K | Feb 2019 to Jul 2021 | 105/106/107/100 |
| 1.5K | Sep and Oct 2021 | 88/89/90/85 |
| 1.5K | Jan 2024 onward | 75/76/77/72 |
| Taurus | All available | 75/76/77/72 |

The 1K Taurus has only two user power levels. The gap in standard 1.5K coverage prevents dating the last transition to 2022. The package dates establish the observed changes, while SPE's rationale remains unknown.

In the [matched 1.3K MID simulations](../hardware/CURRENT-COOLING.md) September 2020 D stayed at MID and approached 90.61 C. November 2021 B and C reached LOW at 154 s. September 2022 A reached LOW at 68 s. The later Taurus revisions also add [current-qualified mismatch flags](../hardware/CURRENT-FEEDBACK.md#taurus-current-sensor-and-antenna-mismatch).

**The firmware release predicts which fallback tables are available. The hardware identity alone does not.** In particular, the 1.5K Taurus acquired a different calibration set while it still accepted only the first simulated series. A month later it accepted series 2 with the same tables. A restore tool should keep calibration separate from user settings, preserve the receiving unit's original bytes and keep a backup tied to the individual amplifier and exact firmware.

These are offline measurements of 37 labels (34 distinct package hashes). The PK5 is the 1K Taurus. The older 1K-FA is outside this study. No physical amplifier or update tool was used. An accepted simulated identity does not establish hardware compatibility. These numbers are unsuitable as factory calibration, RF limits or operating instructions.

## How the calibration history was measured

* [2,676 loader observations](../evidence/history-fields.csv) give the field, EEPROM location, working RAM location, fallback and load site. The original CPU1 loader was replayed across byte inputs 0 through 255. Voltage gain uses separate multi-byte probes. The results were checked against the Startup Lab profiles. A fallback is what the code substitutes for a rejected value. An erased byte can itself be valid, particularly for signed fields. The variant column is a separate FF replay with selector 1 and the voltage probe recorded separately.
* [183 paired starts](../evidence/history-boots.csv) used synthetic EEPROM initialized with the model identity fixture. 120 reached Standby, 63 displayed Wrong Firmware. For each package all accepted inputs gave the same P0, RF and P1 RAM vector. Decode ram_hex as successive bytes in file order for those three field families. The identity column is the starting byte in decimal. After is the value at the end of the run. A series number is an ordinal within the fixture, not proof of a PCB revision. Some early software may just ignore an unfamiliar code.
* [Temperature and timer traces](../evidence/history-guards.csv) record the original MAX calculation and SPI store offsets. With a fixed P0 input of 120 the replay stepped the temperature input from 0 through 150 and verified the pot command (0x1100 OR result). This isolates the temperature adjustment from different base tables. The [eight curves](history-timeline.md#max-steps) include every transition. They describe the MAX path only. On PK5 this is an isolated code path, not a MAX level demonstrated through the POWER key. The separate thermal_trip column is a protection comparison constant.
* P0 is the digital potentiometer code used by the power-control path. RF entries are correction coefficients. Neither gives watts, transistor bias or measured output on its own. There are ten distinct P0 vectors and eleven RF vectors using the independent cells. P and R identifiers refer to this collection only. Counts compare successive available labels within a model. Missing releases can hide intermediate changes.

## Calibration by family

See [SPE-dash menu checks](DASH-MENUS.md) for the distinction between reading settings and reproducing all CAT choices or SET save effects. Oldest first within each model. Each heading gives the date and exact filename. Same-day variants appear in letter order, which does not establish publication order. A change was observed by the listed date and may have appeared in an intermediate release. P and R identify sets of fallback values in the [calibration table](history-timeline.md).

[1.3K-FA](#13k-fa) | [1.5K-FA](#15k-fa) | [1.5K-FA Taurus](#15k-fa-taurus) | [1K Taurus](#1k-taurus) | [2K-FA](#2k-fa)

### 1.3K-FA

#### 2015-10-14 · `14_10_15_A_15s.pk2`

The earliest 1.3K sample uses P1 codes 54/120/220. The cold MAX correction subtracts 15 counts.

#### 2018-07-31 · `31_07_18_C_15s.pk2`

All 33 P0 and 32 RF entries changed. Cold correction fell to 13 counts and P1 moved to 95/175/230.

#### 2020-09-30 · `30_09_20_D.pk2`

Another 33 P0 and 32 RF entries changed. Cold correction rose to 20 counts and P1 MAX to 235. The drive timers changed from 1000/500 to 80/2.

#### 2020-12-02 · `02_12_20_C.pk2`

The sampled calibration defaults, temperature curve and drive timers match September D.

#### 2021-03-09 · `09_03_21_A.pk2`

Ten P0 and ten RF entries changed. Drive timers moved to 100/10. The file ends in A but the application reports B.

#### 2021-11-09 · `09_11_21_B_V3.pk2`

Thirty P0 and 28 RF entries changed. P1 MAX fell to 230. The P5/R5 tables and T3 curve persist through June 2026. With a starting code of 120, T3 holds 100 through input 20, reaches 109 at 29, jumps to 111 at 30 and reaches 120 at 35.

#### 2021-11-09 · `09_11_21_C_V3.pk2`

The calibration tables and thermal comparisons match B. Both revisions use a shared Icom enable flag.

#### 2022-09-21 · `21_09_22_A_V3.pk2`

The accepted identity formats expanded and the thermal trip comparison fell from 90 to 77. The calibration tables stayed the same. CPU1 now tracks the Icom enable flag separately for each input.

#### 2023-09-19 · `19_09_23_A_V3.pk2`

The 160 m ATU boundary moved. At 1837-1839 kHz the nominal selection is now row 5 instead of row 6. Calibration and the tested CI-V address storage stayed the same.

#### 2024-07-26 · `26_07_24_A_V3.pk2`

The ATU nominal and hold limits match September 2023. The Icom address editor still stops at AFh.

#### 2024-10-22 · `22_10_24_A_V3.pk2`

Only three mapped application bytes changed from July, all in the date string. The 612 tested LCD paths outside identification matched.

#### 2026-04-15 · `15_04_26_A_V3.pk2`

The CAT menu now offers polling or passive Y-mode for applicable radios. SYSTEM INFO can indicate a Bluetooth accessory. Command 94 can still truncate a binary reply.

#### 2026-06-08 · `08_06_26_A_V3.pk2`

The serial-number reply now preserves embedded zeros. All 65,536 synthetic serial values gave complete frames. The ATU sub-band table matches April.

### 1.5K-FA

#### 2019-02-13 · `13_02_19_B.pk3`

The earliest standard 1.5K sample uses P1 codes 80/166/230 with a ten-count cold MAX correction. A simulated drive fault cleared OPERATE at 501 ms with COMBINER either off or on. The SWR input set its fault flag at 101 ms. February also has a separate antenna SWR warning path.

**SPE-dash settings.** The July 2019 library passed all seven SPE-dash checks for identities 15 and 25. Separate CAT save samples for both inputs and SET probes on both banks matched July.

#### 2019-07-29 · `29_07_19_A.pk3`

All 73 mapped calibration fields match February. Drive faults cleared OPERATE at 81 ms with COMBINER off and 201 ms with it on. The SWR flag appeared at 51 ms. After a CI-V `1C 03` report, CPU2 ignored ordinary frequency reports across both inputs in the replay. A fresh boot restored reception. See the [pulse trials and serial replay](PK3-2019.md).

#### 2020-04-17 · `17_04_20_A.pk3`

Compared with July 2019, 29 P0 and 30 RF entries changed. Revision A already carries the P5/R5 tables seen later on V3. Cold MAX correction fell to seven counts. The drive countdown retained progress through clear intervals of up to 40 simulated ms in the paired test.

**SPE-dash settings.** SPE-dash selected July 2019. The active-page survey and separate CAT and SET samples matched that library's reference build.

#### 2020-04-17 · `17_04_20_E.pk3`

Compared with A, 30 P0 and 29 RF entries changed. P0 index 0 moved from 56/97/152 to 49/97/185. Cold correction fell to four counts. The drive gap timer dropped from 40 to 2, changing how intermittent faults accumulate. See the [A and E comparison](APRIL-2020.md).

#### 2020-09-30 · `30_09_20_D.pk3`

The P3/R3 tables match April E. Cold MAX correction rose to 20 counts and P1 changed from 80/166/230 to 95/175/235. This package shares its bytes with the September PK2.

**SPE-dash settings.** SPE-dash selected May 2021 and the read survey passed. The CONFIG save probes matched July 2019. May 2021 additionally reset an RX setting in these tests.

#### 2020-12-02 · `02_12_20_C.pk3`

The defaults, cold correction and drive timers match September D. This package shares its bytes with the December PK2.

**SPE-dash settings.** As in September, the survey passed with the May 2021 library, but CONFIG saves had different RX side effects.

#### 2021-04-09 · `09_04_21_B.pk3`

Ten entries changed in each of the P0 and RF tables, giving P4/R4. Cold correction returned to four counts and the drive timers moved to 100/10.

#### 2021-05-13 · `13_05_21_A.pk3`

Cold correction returned to 20 counts without a change to the 73 calibration defaults. SYSTEM INFO showed an IP line in the emulator.

#### 2021-07-01 · `01_07_21_A.pk3`

CPU2 changed. The tested CAT selection layout, calibration defaults and ATU intervals match May.

#### 2021-09-28 · `28_09_21_A_V3.pk3`

CPU2 changed again. The firmware returned to P5/R5 with P1 codes 80/166/235. Identity 35 reached Standby and the CI-V address editor appeared in the sampled releases.

#### 2021-10-18 · `18_10_21_B_V3.pk3`

CPU1 changed while CPU2, calibration defaults and ATU intervals match September. The P1 MAX selector now distinguishes zero from nonzero.

#### 2024-01-24 · `24_01_24_A_V3.pk3`

P1 changed to 95/175/230. The newer identity format was accepted. The separate recovery utility does not establish a standard September 2022 PK3 release.

#### 2025-07-29 · `29_07_25_A_V3.pk3`

The P0 and RF defaults, P1 codes, cold MAX correction and accepted identity samples match January 2024. The Icom editor still reaches AFh.

**SPE-dash settings.** SPE-dash selected June 2026 V3. The active-page check passed even though July lacks its polling/passive menu. The sampled CAT choices match January 2024 V3.

#### 2026-06-08 · `08_06_26_A_V3.pk3`

The sampled calibration values match July 2025. Compared with January 2024, applicable radios offer polling or passive operation and the serial reply preserves binary zeros.

### 1.5K-FA Taurus

#### 2024-05-02 · `02_05_24_A_T.pk4`

The earliest Taurus PK4 sample uses P5/R5 and T3. Identity 61 reached Standby and 62 did not. The Icom editor reaches AFh.

#### 2025-03-28 · `28_03_25_A_T.pk4`

Compared with May 2024, **58 of 73 defaults changed**. These include 29 P0 and 26 RF entries, current gain 69 to 108, P1 MID 175 to 195 and voltage gain 1010 to 995. P0 index 4 changed from 55/100/160 to 61/91/128. T7 holds 110 through input 20 and reaches 120 by 30, unlike the July 2019 PK3 curve with the same ten-count cold reduction.

**SPE-dash settings.** SPE-dash could not select a library for this Taurus release. The sampled CAT choices match January 2024 standard PK3. The June 2026 Taurus cable selector is absent.

#### 2025-04-29 · `29_04_25_A_T.pk4`

CPU1 now accepted both 61 and 62 in the identity trials. CPU2 was byte-identical to March. Calibration remained P7/R7 with curve T7.

**SPE-dash settings.** Neither tested identity selected a library. This release retains the March CAT layout and AFh address limit.

#### 2026-06-08 · `08_06_26_A_T.pk4`

The P7/R7 tables and T7 curve match April 2025. The Icom address ceiling increased from AFh to BFh and the accessory IP display now refreshes immediately. See the [Taurus comparison](TAURUS-DIFF.md).

### 1K Taurus

#### 2026-06-08 · `08_06_26_A_T.pk5`

The only available PK5 sample shares P7/R7 and T7 with the recent 1.5K Taurus builds. This does not establish identical PA hardware. The original non-Taurus 1K is a separate design.

### 2K-FA

#### 2011-05-17 · `17_05_11_A.pk1`

The earliest 2K sample gave a flat MAX result. The thermal comparisons were 73/75/77/70.

#### 2016-03-16 · `16_03_16_A_3s.pk1`

All 30 independent cells in each table changed. MAX now has a 15-count cold reduction. From this revision onward the current offset and gain default to -2 and 111, voltage gain to 1006 and thermal comparisons to 75/77/79/70.

#### 2017-10-11 · `11_10_17_C_3s.pk1`

All 30 independent RF coefficients changed. P0 and the cold MAX correction stayed the same.

#### 2020-08-13 · `13_08_20_A.pk1`

All 30 P0 and 28 RF entries changed, giving P10/R11. The MAX temperature curve matches 2017.

#### 2020-08-13 · `13_08_20_D.pk1`

The independent P0 and RF vectors match revision A. The drive timers remain 1000/500.

#### 2026-06-08 · `08_06_26_A.pk1`

The independent vectors still match August 2020. The two observed RF index-10 differences in RAM fall outside those vectors.

#### EEPROM layout across 2K revisions

The EEPROM stride is ten. Later loaders also read index 10, overlapping the next table and finally the current offset at 0x809B. Those six extra observations are retained in the raw map and excluded from independent comparisons. In all 15 starts on the five later builds, 0x809B changed from FF to FD. The two RF index-10 differences in June 2026 RAM are outside the independent vectors. The write log covers addresses referenced by P0/RF/P1 only, not every EEPROM store. See [calibration inspection](CALIBRATION.md).

## The P1 selector needs separate treatment

0x80A5 is the P1 MAX entry on the smaller models. With erased calibration the isolated routine can return 245 instead of the default 230 or 235. The inputs_for_245 column records the full selector sweep. July 2019 PK3 recognizes 15 and 25, April 2020 includes 26, and September 2021 V3 includes 35. October 2021 PK3 and November V3 PK2 use a zero/nonzero distinction. In 17 builds every nonzero input selects 245. The 2015 and 2018 PK2 samples gave a single result.

For example, April A can select 245 with selector 15 in isolation, yet a cold start with identity 15 ended with 230. The RAM selector sampled at Standby need not have been set when the loader ran. Do not equate a final selector, identity and live calibration. These runs do not resolve every service reload or a unit with valid personalized values.

## Icom CI-V on both inputs

[148 input observations](../evidence/history-icom.csv) combine paired runs with both inputs configured for Icom at 9600 and isolated CPU2 tests. Each seed was tried on both inputs. The paired run captured SPI classes 33/34 and both UARTs through 3 seconds. The direct test separately supplies a configuration word, even where CPU1 would not send that address.

* 18 labels expose an address menu and send FE FE A4 E0 03 FD on **both** UARTs with A4 selected. FF suppressed that query. The first available examples are September 2021 V3 PK3 and November 2021 B/C V3 PK2. These samples predate SPE's September 2022 two-way CAT notice. The query alone does not establish complete equivalence to the later protocol or change SPE's migration guidance.
* The menu ceiling is AF hex on 16 labels and BF on the June 2026 PK4 and PK5. April 2020 A is the only additional CPU2 that polled under a forced A4 configuration. Its paired CPU1 sent FF, as did E. Merely finding A4 still stored in EEPROM does not establish use.
* With the address-capable builds, broadcasts from A4 and 94 produced 14050 and 7100 kHz. A reply from A4 produced 21200. The fourth sample, a 94 reply, returned zero. Repeating from a fresh receiver with 94 first yielded 18120 followed by 21200 for A4. These are 350 ms samples of the last reported frequency. The zero is sequence or timing dependent. The tests do not identify its precise cause or show strict source filtering.

## Intermittent overdrive

[111 paired trials](../evidence/history-drive.csv) asserted the simulated drive comparator for 25 ms, cleared it for 1 ms, the measured gap timer, or that timer plus 1 ms, then reasserted it. Each case starts from the same per-build checkpoint. The table reports the first observed fault bit 0x02 from the initial assertion, sampled on millisecond ticks after reassertion.

| Labels | Active arm / gap (ms) | At 1 ms or exact gap | At gap + 1 ms |
|---|---|---|---|
| 8 including all PK1 and 2015/2018 PK2 | 1000 / 500 | 1001 | 1527 |
| 2 including July 2019 and April A PK3 | 80 / 40 | 81 | 147 |
| 5 including April E and Sep/Dec 2020 PK2/PK3 | 80 / 2 | 81 | 109 |
| 22 remaining labels | 100 / 10 | 101 | 137 |

The countdown continued through the exact gap. One additional simulated tick produced a fresh countdown in every case. April A and E thus had the same initial duration but different treatment of intermittent input. The alternate timer constants in the guard trace were extracted separately. Only the active branch was exercised here. A late LCD warning and the instantaneous fault word can disagree after handling. No physical comparator delay, RF envelope or safe timing follows from these tests.

## Narrowing the Taurus changes

[Boundary probes](../evidence/taurus25-boundary.csv) | [Serial observations](../evidence/taurus25-serial.csv) | [14.050 MHz runs](../evidence/taurus25-14050.csv) | [Relay traces](../evidence/taurus25-14050.paths.csv) | [2024 and 2026 endpoints](TAURUS-DIFF.md)

* March 2025 accepted 61 and rejected 62. April accepted both as series 1 and 2. Both rejected 255. CPU1 changed. The decoded 28,672-byte CPU2 images were identical (SHA-256 0ad78ffb4ee69849e60f9036f36efb040943382c1204da349ae14f3cfa6be79a). This isolates the identity change to CPU1 without claiming it was the only change.
* By March the ATU state-zero guard had moved from 3.50 to 5.00. At 4.99 it stayed in state 0, at 5.00 it selected 12 with flag 0x40. This guard is distinct from PA protection. All four PK4 releases gave identical ordered paths and stop times within each of four matched scenarios. The ideal source-side case took 625 transitions and exited at 31.358 s. This one load cannot establish equivalence elsewhere.
* Remote command 0x94 already worked in May 2024. Both 2025 versions hid a zero address, displayed the announced IP after reopening the page, and rendered FF 00 00 00 as 0.0.0.255. June 2026 gave a Bluetooth indication for that sentinel and refreshed a live IP announcement. The 2025 probes logged no EEPROM writes. They give no evidence of general CAT forwarding.

## Reproduce from the Startup Lab directory

Use the [development environment](../README.md) with the native simulator built. Provide a private package directory with the original filenames. The boot and CAT scripts create new files exclusively, so choose fresh output names. The summary reads the checked-in CSV names. Compare new observations before replacing them.

~~~powershell
python experiments/history_map.py $root
python experiments/history_boot.py $root new-boots.csv
python experiments/history_drive.py $root new-drive.csv
python c-lab/history_icom.py $root new-icom.csv
$a = Join-Path $root '1.5K-FA Taurus/28_03_25_A_T.pk4'
$b = Join-Path $root '1.5K-FA Taurus/29_04_25_A_T.pk4'
python experiments/taurus_boundary.py $a $b new-boundary.csv
python experiments/taurus_serial.py $a $b new-serial.csv
python simulator/taurus_compare.py $a $b new-14050.csv
~~~

Without any firmware, run `python simulator/history_summary.py` to regenerate the timeline and change list, then `python -m unittest test_history test_catalog29 test_catalog37 test_taurus`. The tests check consistency of the saved results. They do not execute the private packages.
