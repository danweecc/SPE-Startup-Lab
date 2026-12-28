# Two ways an OFF save can change exciter power settings

[Stock Firmware Issues](STOCK-FIRMWARE-ISSUES.md) · [Build list](save-study/stock.csv) · [RAM and EEPROM locations by build](bounds-study/sample.csv)

**Entering OPERATE with PTT released was sufficient to overwrite part of input 2's power table on 19 simulated profiles.** OFF saved the changed bytes. Remaining in standby for the same interval preserved those input 2 bytes. Both paths can already have the separate input 1 overlap described below.

The original CPU1 and CPU2 applications ran together. These are observed stores and persisted bytes on synthetic boards. Hardware series, enabled bands and radio configuration determine whether an owner can see a particular change. No customer EEPROM or amplifier was used. The addresses are hexadecimal offsets. These tables hold exciter-power parameters, separate from the ATU relay memories and RF meter calibration.

## Affected builds

| Original applications in the tested layouts | Input 1 after OFF | Additional input 2 area after OPERATE and OFF |
|---|---|---|
| 1.3K-FA 14_10_15_A_15s and 31_07_18_C_15s | 821E–8223 | 8242–8247 |
| Other 11 tested 1.3K-FA packages, 12-slot fixture | 8221–8223 | 8247 |
| 1.5K-FA 29_07_19_A, 17_04_20_A and 17_04_20_E | 821E–8220 | 8242–8244 |
| 2K-FA 16_03_16_A_3s, 11_10_17_C_3s and 13_08_20_A | 821E–8220 | 823F–8241 |
| Remaining 10 1.5K-FA, four 1.5K Taurus, one 1K Taurus and two later mapped 2K layouts | No change observed | Two-byte gap before sample buffer |
| 2K-FA 17_05_11_A | No corresponding table mapped | Unassessed |

On the 12-slot mapping, slot 11 is 60 m and slot 12 is 4 m. On 11-slot mappings the last slot is 60 m. A one-byte overlap at 8247 affects only the last triplet's MAX entry when that slot is in use. The input 1 defect can substitute the first triplet of input 2 or, for six-byte overlaps, its first two triplets.

## Worked example for 08_06_26_A_V3.pk2

| CPU1 RAM | Use |
|---|---|
| 16C8–16EB | Input 1, 36 bytes |
| 16E9–170C | Input 2, 36 bytes |
| 170C–17FF | 61 four-byte samples |

1. The two loaders write the same three RAM addresses at 16E9–16EB. In the bounded seed 13 trial, input 1 EEPROM 8221–8223 changed from decimal 47, 48, 49 to 1, 2, 3 on shutdown. The two EEPROM ranges themselves are disjoint.
2. OPERATE initializes the adjacent sample buffer. Its first word starts at the **last byte of input 2**. CPU1 application offsets 120D8 and 12120 wrote into this buffer. No settings key was pressed.
3. OFF writes input 2 from working RAM. EEPROM 8247 started at **0x24**. It ended at **0x24** in standby, **0x00** following OPERATE without PTT and **0x18** in the driven simulation. These are test bytes, not power readings in watts. The sample-dependent result need not be zero.

[Standby control](bounds-study/idle.csv) · [OPERATE only](bounds-study/operate.csv) · [OPERATE plus simulated input](bounds-study/activity.csv). The three files encode before and after fields as hexadecimal byte strings. In the driven replay, the first overlapping writes preceded PTT in all 19 cases. Nine of the 11 later 1.3K fixtures ended at 0x18. September and December 2020 ended at zero.

## What the audit measured

* [111 loader and OFF traces](bounds-study/summary.csv) used three power-table patterns spanning 1–49. CPU1 read-driver calls furnished 195–402 distinct candidate RAM destinations per run after a stack exclusion. [Shared destinations](bounds-study/shared.csv) include the source EEPROM addresses and caller offsets. **34 profiles had a shared destination. Only 19 changed power bytes in the tested OFF path.** The other 15 shared slots were outside the observed save extent. A repeated temporary or inactive slot is insufficient evidence of corruption.
* [Persistent differences](bounds-study/changes.csv) records decimal before and after values at startup and OFF. In these fixtures 516 byte differences occurred at startup and 5,268 at OFF across all 111 trials. They include default initialization, normalization and normal saves. The call totals are driver entries. Neither difference counts nor call counts measure physical wear. [Wide stores](bounds-study/wide.csv) in the baseline window were startup clears at 1074–1080.
* [The isolated boundary test](../c-lab/sample_boundary.py) found the same 61-word loop in all 36 mapped applications. It executed the stores with a known source, verified all addresses and transferred only the overlapping bytes to a disposable fixture to test the OFF path. A negative gap is the overlap length with sign reversed. This diagnostic test alone cannot establish reachability.
* [Paired activity tests](../c-lab/sample_activity.py) then executed the original applications without injecting RAM contents. After 2.2 s startup, matched trials waited in standby or requested OPERATE, then waited 2.15 s before OFF. The third added a virtual PTT and ADC stimulus within that interval. All 36 mapped standby controls had zero sample stores. Every mapped OPERATE trial wrote the buffer. The 17 separated layouts showed no overlap. These experiments establish the trigger in the simulator without requiring a real transmission.

The trace targets CPU1 EEPROM reads with direct RAM destinations and the adjacent array. Stack filtering is heuristic. The study does not certify every object in RAM or cover every indirect access, hardware identity, service path or interrupt phase. The separate [IC5 audit](PANEL-AND-RF.md) covers CPU2 capture storage.

## Backup implications

Keep both requested tables and the original snapshot. Compare the active slot count, input number, band and power level on readback. Flag conflicting values instead of repeatedly writing the same two incompatible entries. An exact restore cannot change the way a stock application reuses RAM. No downgrade, hardware edit or live test is recommended.

From c-lab, use private original applications and disposable simulator fixtures only.

```text
python stock_bounds.py FIRMWARE_DIRECTORY
python sample_boundary.py FIRMWARE_DIRECTORY
python sample_activity.py FIRMWARE_DIRECTORY idle
python sample_activity.py FIRMWARE_DIRECTORY operate
python sample_activity.py FIRMWARE_DIRECTORY activity
python -m unittest test_bounds_study.Bounds.test_settings test_bounds_study.Bounds.test_operate
```
