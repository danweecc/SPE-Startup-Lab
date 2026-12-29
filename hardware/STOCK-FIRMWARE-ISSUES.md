# Original SPE firmware issues and suspected defects

**[Manual ATU SAVE persisted stale L/C values on 13 builds](STALE-SAVE.md).** Correctly seeding the 1K Taurus record adds one case to the earlier 12. Cold boots confirmed the overwrite. The matched automatic search produced the same result in both timing cases.

[CPU1 lost band request, filter response and replacement readback](FILTER-REQUEST.md)

**Suspected switching defect in 13 builds.** In keyed, CAT-off replay, CPU1 recorded the 3.600 MHz tuner row while still commanding the 14.060 MHz filter. The mismatch survived three simulated seconds and cleared after release and re-key. It depended on arrival time. Physical contact state and real RF exposure remain unverified. See [Retained destinations and stale filter selection](DESTINATION.md).

[Per-build results](save-study/stock.csv) · [Hardware index](README.md) · [Replacement firmware timing](SAVE-TIMING.md)

These findings concern the original SPE applications executed in Startup Lab. They are independent of timing issues in the replacement C firmware. Tests used virtual boards, synthetic EEPROM and controlled inputs. No test establishes a failure rate on real units or a manufacturer diagnosis. The 1K Taurus here is a PIC32 product. The older 1K-FA is outside this collection.

**For backup and restore, preserve the original data before a shutdown or menu save.** A clean readback immediately after a restore can miss a change made later by OFF. Compare each input separately, including the last bands. Do not reproduce transmitter or protection experiments on an amplifier.

| Original applications | Packages | Power bytes changed on OFF with low test values | Builds with a wrong inhibit release in the PTT2 sweep | Wrong releases |
|---|---:|---:|---:|---:|
| 1.3K-FA | 13 | 13 | 11 | 48 |
| 1.5K-FA | 13 | 3 | 9 | 39 |
| 1.5K Taurus | 4 | 0 | 4 | 20 |
| 1K Taurus | 1 | 0 | 1 | 5 |
| 2K-FA | 6 | 3 | 6 | 12 |
| **Total** | **37** | **19** | **31** | **124** |

The power columns describe the tested fixtures. Series-specific layouts can leave some slots inactive, particularly 4 m on the 1.3K-FA. One 2011 package has no mapped power table at these addresses. The two studies use different stimuli. A zero means the condition was not observed in that test.

## 1. Power tables share working RAM and OFF saves the wrong values

**Reproduced data corruption in the simulator.** The EEPROM tables are separate. Some loaders place the second table too close to the first in working RAM. A later save copies the overwritten values back to EEPROM. These bytes set the exciter power by input, band and level. They are separate from ATU memories and the PA meter calibration.

| Tested layout | Input 1 bytes changed | What shares storage |
|---|---|---|
| October 2015 and July 2018 1.3K | 0x821E–0x8223 | Last two triplets against the first two of input 2 |
| Other 11 tested 1.3K profiles with 12 slots | 0x8221–0x8223 | Input 1 slot 12 against input 2 slot 1 |
| July 2019 and both April 2020 1.5K | 0x821E–0x8220 | Input 1 slot 11 against input 2 slot 1 |
| March 2016, October 2017 and August 2020 A 2K | 0x821E–0x8220 | Input 1 slot 11 against input 2 slot 1 |

The [first replay](save-study/alias.csv) put tags 1–72 at 0x8200–0x8247 and pressed virtual OFF without a power edit. The [bounded replay](save-study/bounded.csv) repeated the test with a pattern restricted to 1–49, keeping potential aliases distinct. Both found the same 19 affected builds. On 31_07_18_C_15s.pk2, the first run also changed 0x8232–0x8247. Those 22 bytes correspond to tags 51–72 and stayed intact with smaller values. Treat them as value-dependent normalization. The six overlapping bytes still changed.

**A concrete fix in the 2K-FA.** In 13_08_20_A.pk1 each table holds 33 bytes. RAM starts at 0x1578 and 0x1596, only 30 bytes apart. The first input's 60 m values 31/32/33 became the second input's 160 m values 34/35/36. In 13_08_20_D.pk1 the second base moves to 0x1599. Both new OFF replays preserved the table in D. The earlier isolated instruction replay also identified a second collision in A. The sample buffer starts at 0x15B4 and a 32-bit store at CPU1 application offset 0x14344 can overwrite the last three input 2 bytes. D moves that buffer to 0x15BC. This second mechanism requires sample activity and is not counted separately in the OFF column. See the [isolated replay rows](save-study/2k-power-replay.csv).

**Practical consequence.** A restore loop cannot make two different values coexist at the same RAM address. Report the conflict and keep both requested values in the backup. On a layout with inactive bands, check which affected slots the hardware actually uses. Do not infer compatibility from the date or attempt a downgrade on this evidence.

### A second overwrite triggered by OPERATE

**All 19 affected layouts also expose the end of input 2 to a 61-word sample buffer.** A matched replay held PTT released with no drive, entered OPERATE and then requested OFF. In all 19, the extra bytes changed to zero. Standby controls preserved the same input 2 bytes. With virtual drive, some builds saved sample-dependent values. This extends the earlier isolated 2K result to a reachable operating path. Read the [per-model addresses and controlled comparisons](POWER-TABLE-BOUNDS.md) before interpreting a power backup.

## 2. An older SPI selection can release the wrong transmitter inhibit

**Reproduced timing-dependent mismatch.** In the [original sweep](PTT-SELECTOR.md), PTT2 selected input 2 on RD7. At the 80 ms observation, the inhibit commands released input 1 in 124 of 3,774 tests, input 2 in 3,242 and neither in 408. Each build received 51 timing offsets with each of two CAT configurations. The [finer replay](rf-study/zoompeer.csv) reproduced 41 mismatches across 23 builds in four selected offsets per build.

CPU2 accepts the PTT2 request. A type 0x23 CPU1 status word can subsequently restore the old input number. The observed 0x30 release has no input number of its own. In [190 paired diagnostic replays](SPI-ARBITRATION.md), suppressing the old selection report corrected all 124 mismatches while preserving the other outcomes. Some words had already left the queue when PTT changed. Flushing a queue alone cannot address all cases.

The verified mismatch is between digital selections. Physical inhibit polarity on smaller boards, radio response and actual RF remain unverified. A replacement should bind release to a current request and matching input, and keep both inhibited on disagreement.

## 3. Other reproducible behaviors requiring qualification

The [IC5 capture replay](PANEL-AND-RF.md#cpu2-ic5-on-rd12) found a buffer that stopped updating after three samples on 29 smaller models. The observed path has no identified consumer. The electrical source remains unknown, so this is not classified as a confirmed control failure.

| Finding | Evidence | Remaining uncertainty |
|---|---|---|
| Cached REMOTE ON state during SPI loss | [25 pairs and 100 trials](../docs/SPI-LOSS.md). CPU1 used the last report, and link recovery could initiate shutdown without another key press. | Intentional hold policy versus stale state. No generalization to untested releases. |
| Brief PTT release can produce later switching | [37-pair timing sweep](PTT-REKEY.md). A sampled dropout could cycle KIN after PTT returned. | Physical contact movement and RF depend on circuit timing. |
| Bias request can resume soon after a relay command | [2K revision comparison](BIAS-DIFF.md), [16 flagged builds](CONTACT-EXPOSURE.md) and [RF checks](RF-GATE.md). The tested paths proceeded with synthetic RF still present. | No measurement of hot switching. Secondary hardware inhibition remains possible. |
| Watchdog recovery | [74 application traces](WATCHDOG-RECOVERY.md). No application-level service observed. | Bootloader and configuration words are missing. This does not establish that the installed watchdog is disabled. |

## Reproduce and maintain

Use a private firmware directory and disposable fixtures. From c-lab run the following. The summary joins the two OFF runs with the existing PTT, zoom and contact studies. The existing 2K isolated replay is separate historical evidence.

```text
python table_alias.py FIRMWARE_DIRECTORY ../hardware/save-study/alias.csv
python table_alias.py FIRMWARE_DIRECTORY ../hardware/save-study/bounded.csv --bounded
python stock_findings.py
```

For future findings record the exact package, hardware identity or fixture, initial settings, triggering sequence, expected and observed behavior, persistent effects, counterexample and relevant trace. Keep simulator errors separate. Promote concerns about RF exposure to confirmed physical faults only with independent circuit or measurement evidence.
