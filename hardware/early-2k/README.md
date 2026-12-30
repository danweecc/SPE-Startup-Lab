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

[Boot and drive checks](web.csv) found RF1 high at the first 1,001 ms sample after sustained simulated drive trip in each release. This measures the digital output with 1 ms sampling. It cannot establish analog shutdown delay. All seven share a modeled admission code of 350 and detector factors of 150 forward and 100 reverse. [Backend parity](parity.csv) covers ten checkpoints through 4.2 s for reference, native sequential and parallel execution. [Fidelity tests](../FIDELITY.md) cover LCD response, CAT band selection, SET entry and protection. The settings tests below use a separate menu adapter.

## Repeat offline

Set up the [experiment environment](../../experiments/README.md) with simulator, experiments and c-lab on PYTHONPATH. Run from the project root with a directory containing the seven named files. These tests write local CSVs and use virtual devices only.

```sh
python experiments/early_2k.py LIBRARY web.csv
python c-lab/early_atu.py LIBRARY sequence.csv
```

## SPE-dash LCD-only qualification

**Historical simulator experiment only.** SPE-dash requires STATUS and does not support these LCD-only releases. The experimental settings connection and its compatibility entries were [removed](https://github.com/danweecc/SPE-dash/commit/8ad724a). Users should upgrade their amplifier firmware. The LCD ONLY indication after power-on can still confirm a standby screen.

The [experimental SPE-dash server](https://github.com/danweecc/SPE-dash/blob/761c675/docs/early-2k-lcd.md) passed the settings tests on all seven virtual boards. On the 2011 and 2012 releases it uses library 24. March 2013 has a dedicated library 44 for 60 m. The older server observations below explain why this was necessary.

[Qualification results](dashboard.csv) record simulated milliseconds. Each six-page survey, full backup and comparison read issued zero EEPROM writes. Full backups took 81.9 to 84.8 simulated seconds. The test swapped CAT NONE and ICOM ALL at 9600 on the two inputs, switched the fan from Normal to Quiet and changed one antenna on each input. March 2013 selected ANT4 on 60 m. Every changed setting was read back before restoring the original backup. The five-setting restores took 238 to 251 simulated seconds. Each changed five bytes, with 221 write requests on profile 24 and 237 on profile 44. All final settings matched. This compares exported fields, not a byte-exact rollback.

Two additional randomized restores per release started with four antenna assignments and fan mode changed in a disposable EEPROM. All 14 passed the cold restart comparison, including direct checks of the five restored bytes. The web view showed LCD ONLY for these seven releases and ONLINE for the August 2020 D control. Switching to Operate before a March 2013 settings request caused a fresh screen check to refuse it. Live STATUS telemetry remains unavailable. No physical device was used.

To repeat with [SPE-dash source at 761c675](https://github.com/danweecc/SPE-dash/tree/761c675), set up the [batch environment](../../experiments/README.md) and define DASH and LIBRARY as described below. The server includes its own adapter example. Use new private output folders. LAB2 uses a different loopback port per server. The full job can take several minutes.

```powershell
$env:SPE_FAST = "native"
cargo build --locked --manifest-path "$DASH/server/Cargo.toml" --bin spe-server --example early
python experiments/early_dashboard.py "$LIBRARY" "$DASH/server/target/debug/spe-server.exe" dashboard-results
python experiments/early_random.py "$LIBRARY" "$DASH/server/target/debug/examples/early.exe" dashboard-results cold-results
```

## Early 2K-FA settings in SPE-dash 0.5.22

**None of the seven qualified for normal connected backup and restore.** Six passed an isolated test of the SPE-dash menu engine. The seventh has a different antenna grid. These results predate the simulator experiment above.

| Firmware | Six menu checks against 17_05_11_A | Backup through the LCD adapter | Restore and cold restart |
|---|---|---|---|
| 14 Oct 2011 D | Matched | Both inputs | Matched |
| 12 May 2012 G, I, Jq | Matched on each | Both inputs | Matched on each |
| 10 Nov 2012 B | Matched | Both inputs | Matched |
| 23 Nov 2012 H | Matched | Both inputs | Matched |
| 19 Mar 2013 R | Partial, 60 m added | Antenna page locked | Refused with zero writes |

### Connection test

The [stock server](https://github.com/danweecc/SPE-dash/tree/7615328) used a fresh configuration, LAB2 on localhost, a 4.5 s virtual boot and 40,000 further simulation steps before the settings request. On all seven it refused the request because the amplifier was offline. Three separate command 0x90 probes per build produced zero UART response bytes in 350 ms windows. Command 0x80 returned 371-byte LCD frames. The August 2020 D control came online and passed the server survey over the same bridge. These results cover the simulated serial path and timing tested here. They do not prove that STATUS is absent in every mode.

In a separate check we sent 0x90, 0x80, 0x90, 0x81 and 0x90 on a fresh board, allowing 500 ms per command. The received byte counts show that enabling or ending remote LCD mode did not change STATUS availability.

| Release | STATUS before | LCD on | STATUS during | LCD off | STATUS after |
|---|---:|---:|---:|---:|---:|
| May 2011 A, menu reference | 0 | 371 | 0 | 0 | 0 |
| All seven additions | 0 | 371 | 0 | 8 | 0 |
| August 2020 D, control | 76 | 371 | 76 | 8 | 76 |

### Menu engine test

The [offline Rust adapter](../../experiments/early.rs) invokes SPE-dash's original menu jobs directly. It passes only approved key requests to the [dual-processor runner](../../experiments/early_menus.py), which reads the firmware's LCD replies. It does not fabricate a STATUS packet. This isolates the menu logic from the server's connection check. No change was made to the live dashboard.

[Results by build](menus.csv) cover MAIN, antenna assignments, tunable antennas, RX-only antennas, power-supply fan and CAT. All seven surveys and backup reads issued zero CPU1 EEPROM writes. The six complete reads took 254 keys each. The March read took 183 because the antenna page was locked. All seven exported both CAT inputs. The fan page was recognized but exported an empty settings map, so the backup cannot be assumed to preserve the selected fan mode. Only the tested combinations are covered.

On a separate disposable boot for each of the six matches, we changed the first 40 m assignment on inputs 1 and 2 from ANT1 to ANT4 and ANT5 respectively, and swapped the CAT selections from NONE / ICOM to ICOM / NONE. The original backup restored NONE on input 1 and ICOM ALL at 9600 baud on input 2. The 40 m assignments returned to ANT1. Each restore used 532 key requests and 216 EEPROM write requests. A fresh read and a read after restarting both CPUs matched the original model, release, hardware descriptor, active input, CAT and both SET scopes with zero readback writes.

**This is a logical settings restore.** Of 90 changed bytes per restore, four were the intended edits at 0x8005, 0x8019, 0x8029 and 0x8044. The other 86 began erased on these synthetic boards. They were populated during the saves. A settings export cannot replace a full EEPROM snapshot.

The March 2013 R build showed three extra antenna stops for 60 m. SPE-dash's [hardware check](https://github.com/danweecc/SPE-dash/blob/7615328/core/src/menu/hardware.rs) expects ten bands for library 24. Its refusal after 110 keys and zero writes is the expected safeguard. An eleven-band profile needs separate testing before restoring this release.

### Repeat the settings tests

Use a disposable checkout of SPE-dash at 7615328 and the [batch environment](../../experiments/README.md) from the Startup Lab root. Set DASH to that checkout and LIBRARY to the directory containing the seven PK1 files. Leave LAB2 port 17332 free. In PowerShell run

```powershell
$env:SPE_FAST = "native"
New-Item -ItemType Directory -Force "$DASH/server/examples" | Out-Null
Copy-Item experiments/early.rs "$DASH/server/examples/early.rs"
cargo build --locked --manifest-path "$DASH/server/Cargo.toml" --bin spe-server --example early
python experiments/early_menus.py "$LIBRARY" "$DASH/server/target/debug/examples/early.exe" "$DASH/server/target/debug/spe-server.exe" private-results
```

Use a new results directory. Keep the raw JSON files private. The CSV omits the full SYSTEM INFO screens. To repeat the separate positive control, use the same LAB2 test with 13_08_20_D.pk1.
