# Early Expert 2K-FA firmware, 2011 to 2013

The most useful split for simulator users is the order of PTT and TUNE. The most useful split for developers is inside 2012. **All five 2012 CPU2 images match byte for byte**, while CPU1 changes how the tuner starts and which networks it tries. The late November H build behaves more like May G and I than the earlier November B in our trials.

Mark G4FPH contributed [the collection in issue 1](https://github.com/danweecc/SPE-Startup-Lab/issues/1). The ZIP SHA-256 is `ff837ceae039899964e4bb660cf5ca9646d8d08bee05ad1fa066ae0f50308c61`. Extract locally and select each PK1 with **Firmware → Open file** in the source checkout. The [catalogue supplement](../../evidence/stock-only.json) identifies each package and processor. We preserved the original filenames. IDs 38 through 44 have stock pairs only. The [register](../../docs/FIRMWARE-REGISTER.md) lists all 13 2K-FA releases available for testing.

## Changes in chronological order

[Binary comparison](web.diff.csv) counts bytes that differ at the same offset in the common length of successive application images, starting with 17_05_11_A. An extra 4 KiB page is counted separately in the page column. Moving a function may change thousands of positions. Only the instruction and execution evidence below supports functional interpretations. Dates come from embedded release labels. The order of variants on the same day is for comparison and does not establish a release lineage.

| Date and ID | CPU1 pages | Changed CPU1 / CPU2 bytes | Main observation |
|---|---:|---:|---|
| 2011-10-14 D · 38 | 22 | 73,083 / 11,514 | PTT first. New voltage and fan mode wording |
| 2012-05-12 G · 39 | 23 | 75,586 / 13,504 | TUNE first. Thermal steps change |
| 2012-05-12 I · 40 | 23 | 48,542 / 0 | Additional expander update |
| 2012-05-12 Jq · 41 | 23 | 50,642 / 0 | Band-dependent search routine |
| 2012-11-10 B · 42 | 23 | 47,561 / 0 | Separate 160 m branch |
| 2012-11-23 H · 43 | 23 | 74,396 / 0 | Earlier search pattern returns |
| 2013-03-19 R · 44 | 24 | 75,292 / 14,800 | 60 m, revised calibration, new CPU2 |

CPU2 occupies six pages throughout. Code offsets below refer to the start of each CPU1 application. L and C numbers are digital codes. They do not specify component values.

### 2011-10-14 D

Relative to May A, LCD strings include V_PA MUL, NORMAL MODE (ALL MODES) and QUIET MODE (SSB ONLY). The temperature routine changes state at modeled inputs 73, 75 and 77, returning at 70 or below. The 40 m standby meter factor per 100 is 132. This was the only new release to start the search with PTT already asserted in the test below.

### 2012-05-12 G

The thermal steps move to 75, 77 and 79 with the same return point in the later builds studied. The text includes COMB.BAL., FAN SPINNING and POSSIBLE MODULE FAULT. The standby meter factor falls to 117. The TUNE-first sequence now works. Several changes coincide here, so the CPU responsible for the ordering change cannot be isolated from this comparison alone.

### 2012-05-12 I

The CPU1 body near G +0x80C4 maps to I +0x839C. I adds a call at +0x849C to +0x8294 with the byte at s1+8. It uses the low two bits on the expander register 0x13 update path. The exact physical contacts are unresolved. The three tested searches matched G in time, transition count and final SWR.

### 2012-05-12 Jq

CPU1 calls +0x8BEC from +0x92C0 and +0x96B8. The helper reads the band at RAM offset 0xE22 plus 16 times the input index. Indices 0 and 1 pass 16/32 to the L/C routines, index 2 passes 4/8, and 3 through 9 pass 0/0. These are helper arguments. The first nonzero L actually observed at 1.850 MHz was 8. At 7.025 MHz the search took 11.171 s versus 5.589 s in I, ending at 1.297 versus 1.364 SWR.

### 2012-11-10 B

The corresponding call sites are +0x9304 and +0x96FC. The 160 m branch now passes 32/292 (0x20/0x124). The next two bands retain 16/32 and 4/8. This changed 160 m in the trial. The 40 and 20 m outcomes matched Jq.

### 2012-11-23 H

The Jq/B band helper pattern disappears. The input index moves from RAM offset 960 to 968 decimal and TX from 782 to 790. Three searches reproduce G/I results. A date comparison alone is a poor way to choose an ATU or memory layout.

### 2013-03-19 R

The per-input band structure grows from 16 to 20 bytes, with 11 bands instead of 10. The new strings include 60 m antenna entries and 8/N/1 serial parameters. The helper at +0x8F94 reads 0xE3A plus 20 times input. Indices 0, 1 and 2 use the B values. The 60 m addition does not imply every menu or serial mode was exercised.

At 40 m the LOW/MID/MAX P0 fallback codes change from 35/90/155 to 24/75/130, RF MID/MAX from 110/105 to 118/114, and current offset from 0 to −3. The calibration inventory grows from 64 to 70 fields. The standby meter factor becomes 126. See [meter samples](../../evidence/meter-stock-only.csv). In the seeded boot fixture only R wrote EEPROM, changing 0x809B from FF to FD and 0x80E0 from FF to 00. Booting again with that image produced no further writes in three seconds. Preserve the full image before comparing revisions. This does not establish migration safety on real equipment.

## What the paired simulation showed

[42 trials](sequence.csv) used fresh checkpoint restores at 1.850, 7.025 and 14.050 MHz with a synthetic 50 + j30 Ω load, nominal 5 W, simulated contacts and the combined detector response. The productive order reached state 9 and issued three EEPROM writes in all 21 cases. Reversing it left state 15 with zero transitions and zero writes at the 3.5 s observation limit in all 21. This describes the timing of this fixture. It is not a physical operating procedure.

| 1.850 MHz | First nonzero L / C observed separately | Transitions | Simulated seconds | Final modeled SWR |
|---|---|---:|---:|---:|
| D | 1 / 8 | 103 | 6.771 | 1.405 |
| G, I, H | 1 / 8 | 156 | 7.857 | 1.383 |
| Jq | 8 / 32 | 193 | 11.124 | 1.127 |
| B | 16 / 64 | 146 | 9.009 | 1.296 |
| R | 16 / 64 | 169 | 10.092 | 1.142 |

[Boot and drive checks](web.csv) found RF1 high at the first 1,001 ms sample after sustained simulated drive trip in each release. This measures the digital output with 1 ms sampling. It cannot establish analog shutdown delay. All seven share a modeled admission code of 350 and detector factors of 150 forward and 100 reverse. [Backend parity](parity.csv) covers ten checkpoints through 4.2 s for reference, native sequential and parallel execution. [Fidelity tests](../FIDELITY.md) cover LCD response, CAT band selection, SET entry and protection. Full menu equivalence and settings restore remain unverified.

## Repeat offline

Set up the [experiment environment](../../experiments/README.md) with simulator, experiments and c-lab on PYTHONPATH. Run from the project root with a directory containing the seven named files. These tests write local CSVs and use virtual devices only.

```sh
python experiments/early_2k.py LIBRARY web.csv
python c-lab/early_atu.py LIBRARY sequence.csv
```
