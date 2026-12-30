# What changed in SPE calibration, CAT and protection?

**Earlier 1.5K-FA release.** [February versus July 2019](PK3-2019.md) adds a separate stock comparison. The February build waits longer before reacting to drive and SWR fault inputs. July changes Icom message handling and makes drive timing depend on COMBINER.

[Chronological table for the original 37 packages](history-timeline.md) | [632 individual changes and additions](../evidence/history-changes.csv) | [Inventory and hashes](../evidence/firmware-index-37.csv)

## Thermal derating by revision

[All 37 packages in date order by family](../evidence/thermal-history.csv) match the earlier guard survey for the trip byte. Values are internal comparisons in the order MID cap / LOW cap / trip / clear. They can differ from the displayed temperature through sampling, thresholds and sensor lag.

| Family | Available dates | Comparison values |
|---|---|---|
| 2K | 2011, then 2016 onward | 73/75/77/70, then 75/77/79/70 |
| 1.3K | 2015 and 2018 | 75/77/79/70 |
| 1.3K | Sep 2020 to Mar 2021 | 105/106/107/100 |
| 1.3K | Nov 2021 B and C | 88/89/90/85 |
| 1.3K | Sep 2022 onward | 75/76/77/72 |
| 1.5K | Jul 2019 to Jul 2021 | 105/106/107/100 |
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

### 1.3K-FA

2015 to 2018 changed all 33 P0 and 32 RF entries. The cold reduction moved from 15 to 13 counts. September 2020 changed another 33 and 32 and introduced the 20-count curve. December matches September. March 2021 changed ten entries in each table. November 2021 B changed 30 P0 and 28 RF entries, and P1 MAX fell from 235 to 230 on the default path.

November B and C through June 2026 share P5/R5 and curve T3. The September 2022 change in accepted identity formats and thermal comparison (90 to 77) therefore did not require a different P0 or RF fallback table. T3 holds 100 through input 20, reaches 109 at 29, jumps to 111 at 30 and recovers 120 at 35.

### 1.5K-FA

April 2020 A already carries the P5/R5 tables later seen on V3. Compared with July 2019 it changed 29 P0 and 30 RF entries. [April E](APRIL-2020.md) changed 30 and 29 respectively relative to A. At index 0, P0 LOW/MID/MAX went from 56/97/152 to 49/97/185. The cold reduction went from 7 to 4. September and December retained E's P3/R3 but changed the reduction to 20 and P1 from 80/166/230 to 95/175/235. Those two packages share their bytes with their PK2 counterparts.

April 2021 B moved to P4/R4 with the 4-count curve. May restored the 20-count curve without changing those tables. September V3 returned to P5/R5 and P1 80/166/235. By January 2024 P1 was 95/175/230 and the newer identity format was accepted. The available 2025 and 2026 PK3 releases retained this combination. No normal September 2022 PK3 is assumed from the separate recovery file.

### 1.5K Taurus and 1K Taurus

Between May 2024 and March 2025 **58 of 73 defaults changed**. The breakdown is 29 P0, 26 RF, I gain 69 to 108, P1 MID 175 to 195 and V gain 1010 to 995. P0 index 4 changed from 55/100/160 to 61/91/128. T7 holds 110 through input 20 and reaches 120 by 30. It differs from July 2019 PK3 even though both subtract ten at the cold end.

March and April 2025 and June 2026 share P7/R7 and T7. The sole June 2026 PK5 sample also shares those defaults. That does not establish identical PA hardware.

### 2K-FA

From 2011 to 2016 all 30 independent cells in each table changed. A flat MAX result gave way to a 15-count reduction. In 2017 all 30 RF coefficients changed while P0 stayed fixed. August 2020 A changed all 30 P0 and 28 RF entries. D and June 2026 retained those vectors. The 2016 onward I offset/gain defaults are -2/111 and V gain is 1006.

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
