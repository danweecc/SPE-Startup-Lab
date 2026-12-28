# Standard 1.5K-FA on 17 April 2020, A versus E

**The most consequential changes are how CPU1 handles intermittent overdrive, the calibration values it substitutes, and its cold MAX correction.** CPU2 also changed how it handles an explicit Icom address. Neither tested menu exposes that option. Both revisions produced the same long automatic tune on the recorded 14.050 MHz load.

These conclusions come from offline replay of the supplied applications. They do not establish SPE's intent, release order beyond the labels, suitability for a particular unit, RF output in watts or safe operating limits. No physical amplifier, programmer or vendor bootloader was used. The results below refer to the standard 1.5K-FA, not the Taurus.

## What was compared

| Property | 17_04_20_A.pk3 | 17_04_20_E.pk3 |
|---|---|---|
| Stable Lab ID | 31 | 29 |
| SHA-256 prefix | 649e799a23da58c8 | 114f2db4db6d87c0 |
| CPU1 main entry offset | 0x15E1C | 0x15CB8 |
| CPU2 main entry offset | 0x4A70 | 0x4970 |
| CPU1 MAX replay start | 0x7010 | 0x6FEC |
| CPU1 P0 SPI store | 0x685C | 0x6864 |
| CPU1 final temperature comparison | 0xCE88 | 0xCD04 |

Each checksum-verified package has 32 CPU1 pages and seven CPU2 pages of 4096 bytes. CPU1 page zero matched. Of 131072 CPU1 bytes, 101950 differed at equal offsets. All CPU2 pages differed, with 14634 of 28672 bytes different. Much of the code moved. These counts measure file differences only. See the [full hashes](../evidence/firmware-index-37.csv) and [comparison data](../evidence/april-comparison.json). All code locations are offsets within the named application.

## Protection against intermittent overdrive

CPU1 samples the active-low RA14 input. The default countdown starts at 80 on both releases. The second timer remembers a brief clear interval during a trip. Its reload changed from **40 in A to 2 in E**. The alternate selector path gave 200 and 50 on both. The isolated routine replay tested both selector paths. The paired test below exercised the default path.

With a virtual input held active continuously, both set fault bit 0x02 on sample 81. With a break in the input, A often kept counting through the break while E restarted. This can change whether an intermittent indication produces a warning.

| Clear interval after 45 active ms | A first fault, ms | E first fault, ms |
|---:|---:|---:|
| 0 | 81 | 81 |
| 2 | 81 | 81 |
| 3 | 81 | 129 |
| 10 | 81 | 136 |
| 35 | 82 | 161 |
| 40 | 87 | 166 |
| 41 | 167 | 167 |

The [26 paired traces](../evidence/april-drive.csv) start from a paused simulated transmission with virtual identity 25. Each row restores that checkpoint, asserts the digital indication, clears it for the specified interval and then asserts it again. Times start at the first assertion. Columns in the compact samples are state, clear timer and fault countdown. The observed boundary depends on sampling phase. This test does not determine an input wattage or an analog detector delay. It should not be reproduced by overdriving an amplifier.

The thermal sweep found the same MID, LOW, trip and recovery comparisons at 105, 106, 107 and 100. The isolated alarm dispatcher returned the same six messages for SWR, input overdrive, overheating, possible module fault, amplifier alarm and low efficiency. The sampled SWR pin countdown starts at 50 with a clear timer of 20 on both. These observations do not establish identical protection under every combination of faults.

## Calibration and power control

The [73-field comparison](../evidence/april-calibration.csv) lists EEPROM addresses, working RAM, fallback values and code locations for each image. All mapped EEPROM and RAM addresses match. **59 fallback values changed**, concentrated in two groups of 33 bytes.

| Group | LOW changed | MID changed | MAX changed | EEPROM |
|---|---:|---:|---:|---|
| P0 digital control codes | 10/11 | 9/11 | 11/11 | 0x805F-0x807F |
| RF calibration coefficients | 11/11 | 9/11 | 9/11 | 0x8080-0x80A0 |

For example, P0 MAX index 0 went from 152 to 185, while index 9 went from 190 to 158. There is no uniform adjustment. P1 defaults stayed at 80, 166 and 230. Current offset and gain, timer trim and voltage gain also retained their fallbacks. Do not infer watts, voltage or bias directly from P0 codes.

Eight cold starts covered both revisions, synthetic identity bytes 15 and 25 in decimal, and two calibration seeds. All reached Standby. With erased calibration, all 66 P0 and RF working values matched the respective fallbacks. With valid, nonuniform test values, all 66 matched the stored bytes. No write to those 66 addresses occurred in these starts. Other EEPROM writes occurred. The net differences were at 0xBE, 0xBF, 0xC7, 0xC8 and 0x80E0. This is a startup observation, not a factory reset or upgrade test. Preserve the unit's original calibration.

**Identical stored calibration can still produce different commands.** Replaying the normal MAX branch with a P0 seed of 120 and zero margin produced the following commands. Temperatures are firmware inputs, not an independently calibrated thermometer.

| Temperature input | A | E |
|---|---:|---:|
| 0-21 | 113 | 116 |
| 22-23 | 114 | 116 |
| 24-25 | 115 | 117 |
| 26-27 | 116 | 117 |
| 28-29 | 117 | 118 |
| 30 | 118 | 118 |
| 31 | 118 | 119 |
| 32 | 119 | 119 |
| 33-150 | 120 | 120 |

The sweep isolates the calculation and verifies the SPI word. It does not imply that the complete amplifier would continue operating throughout that range.

## CPU2 and Icom

The [ordinary paired link](../evidence/april-link.csv) used both Icom inputs at 9600 baud. Class 33 and 34 configuration words were 0x840301FF and 0x880301FF on both revisions. Preloading the later CI-V locations 0x80E4 and 0x80E5 with A4 instead of FF did not change those words. No address query appeared during the three-second capture.

The [direct CPU2 replay](../evidence/april-radio.csv) revealed a distinction hidden by CPU1. The harness changed only the low byte of the selected configuration word. This is an internal virtual SPI experiment, not a command available through USB or CAT.

* With FF, both builds accepted frequency broadcasts and replies from two source addresses on both inputs.
* With A4 or 94, revision A issued four frequency queries to the requested address in a 1050 ms window. It still accepted test frames from either source. CPU2 at 0x216C and 0x2210 recognizes radio code 1, retains the address separately and converts its decoder selection to 0x01FF.
* Revision E retained the complete halfword in the corresponding handlers at 0x2148 and 0x21CC. In the explicit-address test it emitted no poll and reported zero for all four fixtures. Restoring FF restored normal decoding.

This supports an internal polling capability in A. It does not establish a user-selectable two-way Icom feature in 2020. Both had the same 24 CAT choices, 86 captured save samples across two inputs and twelve SET observations across two banks. See [CAT saves](../evidence/cat-saves.csv), [bank A](../evidence/policy-a.csv) and [bank B](../evidence/policy-b.csv).

## ATU and relays

The 155 [nominal and hold records](../evidence/atu-ranges-extra.csv) matched, including the special record. CPU1 tables start at 0x1B5CC in A and 0x1B464 in E. Both [TR0003 replays](../evidence/april-atu.csv) used 82.8145 + j27.4115 ohms at 14050 kHz, a simulated 10 W source and the same capacitor convention. The ordered path hashes matched. Both traversed 625 transitions and 55 distinct states in 30.874 simulated seconds from first change to exit state 9. Both finished at L=0, C=8, side=0 and wrote three bytes at 0x104DE-0x104E0. Calculated SWR ended at 1.8597 after reaching 1.8378. The earlier minimum was not the final setting in this trial.

## Six additions to Startup Lab

| ID | Model | File | Fixture identity, decimal |
|---:|---|---|---:|
| 31 | 1.5K-FA | 17_04_20_A.pk3 | 25 |
| 32 | 1.5K-FA | 30_09_20_D.pk3 | 25 |
| 33 | 1.5K-FA | 02_12_20_C.pk3 | 25 |
| 34 | 1.5K-FA Taurus | 28_03_25_A_T.pk4 | 61 |
| 35 | 1.5K-FA Taurus | 29_04_25_A_T.pk4 | 61 |
| 36 | 1.5K-FA | 29_07_25_A_V3.pk3 | 46 |

The [catalogue](FIRMWARE-REGISTER.md) has 37 release labels and 34 unique package hashes. IDs 32 and 33 match the same-date PK2 files exactly. The June 2026 PK2 and PK3 pair also match. The loader prefers the original filename among matching hashes. A renamed copy can be ambiguous. Model labels retain separate identities and workspaces.

For each new package two simulated CI-V changes produced 7140 and 14200 kHz in CPU1 RAM, with band indices 2 and 4 and input 1, bank A, ANT1. All six new packages passed the graphical panel smoke test with active interrupts, a live processor link, Standby, SET, calibration and the bench observer. [All 37 execution comparisons](../evidence/core-37.csv) agreed at 384 checkpoints between reference, sequential C and dual-worker C execution. The [replacement pair results](REPLACEMENT-PAIR.md) include the independent CAT, relay and ATU tests and remaining control-pin differences. These tests do not certify SPE-dash menu-library compatibility or hardware safety.

## Reproduce offline

Use a private directory containing the original filenames grouped by model. Follow the [Startup Lab setup](../README.md) and build the native helper first. Run from tools/startup-lab with fresh outputs. The April scripts replace their named research outputs when redirected as below. No firmware is bundled.

~~~powershell
$library = "D:/private/firmware"
python simulator/core_matrix.py $library my-core.csv --workers 5
python experiments/catalog_scan.py $library my-scan --start 31
python experiments/april2020.py $library
python experiments/april_drive.py $library > april-drive.csv
python simulator/april_link.py $library > april-link.csv
python c-lab/april_radio.py $library > april-radio.csv
python -m unittest test_catalog29 test_catalog37
~~~

The scan reuses the recorded saves for IDs below the start value. Omit --start to run every menu scan. With the replacement pair compiled, run python c-lab/april_radio.py - to reproduce the direct receiver cases without vendor images.
