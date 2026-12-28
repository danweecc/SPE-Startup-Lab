# Switching and protection on 37 dual-PIC32 profiles

[Follow-up on KIN, bias, ALC, phase sensitivity and protection pulses](BIAS-37.md)

Offline investigation using the original application pairs, synthetic EEPROM and a 0.5 ms observation grid. The 1K Taurus is included. The original 1K-FA has a different controller and is excluded. Counts refer to catalog builds, including shared code. All times describe virtual commands or sampled output levels. They cannot establish contact closure, bias removal at the transistor or safe RF timing. Do not use these delays to authorize transmit or force a trip on hardware.

## Why 65.5 and 325.5 ms both occur

In the matched test CPU2 receives Icom CAT while keyed. CPU1 sees 14,038 kHz before PTT. The radio changes to 7,100 kHz 450 ms before release and repeats at +200 and +400 ms. Time zero is PTT release after 800 ms. The last change is the final observed filter or tuner expander change, excluding K_OUT.

| Event relative to release | 30_09_20_D.pk2 | 08_06_26_A_V3.pk2 |
|---|---:|---:|
| CPU2 SPI tag 16 clears | 0.5 | 0.5 |
| CPU1 RF1 high | 14 | 5.5 |
| K_OUT low | 15 | 14.5 |
| CPU2 SPI tag 5 first reports 7100 | 47 | 303 |
| First filter or ATU change | 64.5 | 303.5 |
| Last change | 65.5 | 325.5 |

**256 of the 260 ms difference occurs before CPU1 receives the new frequency.** On the June build RA7 falls at +1.5 and rises at +14.5. Expander 0x22 changes at +303.5 and +324.5, L changes at +325 and C completes at +325.5. CPU1 SPI tag 35 changes at +326.5. RF0 has no rising edge during this release. The observed RA7 pulse ends long before the filter changes.

### CPU2 frequency expiry

On the June build the parser stores through a pointer at CPU2 image offset 0x347C. Tag 5 reads GP-0x7F3C at 0x4764. At 0x4D80..0x4DBC CPU2 arms an age check while a nonzero value is present. It compares the saved timestamp at GP-0x7F50 with a 0x4B0 tick interval using 0x1A20. At 0x4DB4 it clears the frequency when the interval expires. A fresh nonzero value can replace the frequency without refreshing that timestamp.

In **all 18** builds matching this instruction pattern the timestamp stayed at 5050 as the value changed from 14038 to 7100 at -449.5 ms. At +41.5 ms the sampled frequency was zero and the timer was rearming at 6251. At +200.5 ms it held 7100 again. This explains the missed +47 and +175 slots and acceptance at +303. The other 19 lacked this exact pattern and reported at +47 to +48.5. This test does not exclude other timeout mechanisms.

* With repeats, 13 finished at +325.5 and five at +304.5. The other 19 finished at +63 to +146.5.
* With no repeats, or with only a single +10 ms report, the same 18 failed to forward 7100 within 850 ms. All 19 others did.
* With the keyed interval extended by 450 ms and no subsequent reports, all 37 forwarded 7100 at +109 to +110.5.
* One report at +50 reached all 37 at +175 to +176.5 in the original phase. On the June build alone a +41 report was lost, +42 through +45 reached the +47 slot, and +46 reached +175. Changing PTT duration moves these boundaries.

A simulator radio should continue answering CAT requests and confirm the selected route. Neither a one-shot frequency nor a fixed pause guarantees selection.

## What expander 0x21 bit 7 switches

The low seven bits of port A encode L. Bit 7 tracks K_OUT separately. On the 2K-FA drawings pages 27-29, ISO8 drives K_OUT_B through Q1 to K15A. Contact K15B selects direct RF-4 from J5 or filtered RF-2 for the SWR meter. The assignment to smaller boards is inferred from matching behaviour. See [switching evidence](../docs/SWITCH-CONTROL.md).

In all 37 repeat runs K_OUT rose 1 to 2 ms after key-down. CPU1 RF1 went high at or before K_OUT fell, 2 to 30 ms after release, before subsequent route changes. CPU1 RF1 is a bias-control candidate and CPU2 RF0 a supply-control candidate. K_OUT alone cannot establish PA inhibition.

### Counter without CAT

With PTT held, virtual forward and drive samples of 250, and 600 ms per step, every build changed routes while keyed. Each had at least one routing change with K_OUT still high. Sixteen had at least one change with RF1 low. These are digital snapshots of expander writes. Analog protection and RF envelope are separate questions.

| kHz | 14060 | 14050 | 14048 | 14040 | 14038 | 14050 | 14058 | 14060 | 7140 | 7160 | 7140 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 35 profiles |74|74|74|74|73|73|73|74|60|61|60|
| 2011 2K |74|74|74|74|73|73|73|73|60|61|60|
| 1K Taurus |94|94|94|94|93|93|93|94|80|81|80|

At 14.050 MHz approach direction matters. Use the held selector when saving manual changes.

## Active-low hardware warnings

The [2K board evidence](../docs/MOTHERBOARD.md) identifies two CPU1 lines. U28 via D1 and U23A feeds /PW_IN_PROT on RA14. U27 via D4, RC and U23B feeds /SWR1_PROT on RA15. D7 and D6 also feed the analog bias path. CPU2 RA14 is a different supply signal. ADC overheating and supply checks are separate. Pin injection isolates the digital response from the comparator transfer function.

| Held low for 1.5 s | Standby RX | Operate RX | PTT without forward sample | PTT with AN0 and AN2 at 250 |
|---|---:|---:|---:|---:|
| RA14 input overdrive |0|0|37|37|
| RA15 SWR |0|0|15|35|

Counts are builds displaying WARNING, sampled every 5 ms. No unforced forward control displayed it. The 2011 2K uses LCD evidence where STATUS was absent. On 30_09_20_D and 02_12_20_C for both 1.3K and 1.5K the SWR message appeared only around +125 to +230 ms and the drive message around +160 to +270 ms. A final STATUS poll missed these. Two 1.3K builds, 14_10_15_A_15s and 31_07_18_C_15s, stayed in operate TX even in the extended five-second RA15 test. Silence cannot establish that analog protection is absent or that another ADC stimulus would behave the same way.

## Replacement firmware and panel

Use the virtual fault selector to force either line, both, or release. The optional 2K comparator checkbox connects the virtual PA to the existing greater-than 85 W and greater-than 2.5 SWR assumptions with a 5 ms hold. These values are fixtures. The virtual bias gate can suppress output independently of the CPU warning. A single idle assertion holds the replacement. With PTT, forward sample or tuning it latches a fault. Both asserted also latch. Release and reset the simulated pair after a latched trip. STATUS uses D or S, with D taking precedence for both. This deliberately conservative policy does not reproduce every legacy quirk. Physical PA permission stays disabled.

In a writable workspace ANT persists the selection via the settings engine. In read-only mode it is temporary. In settled standby L or C steps start a manual edit. DISPLAY discards it while idle. Manual save uses TUNE with the matching simulated PTT in standby, except that the 2011 2K profile requires receive. The selected route must be valid and settled. A successful save replaces the automatic three-byte record for that route. In all 37 restart tests the automatic 0a3d40 became 0b3e40 at the same address. The 20 m ANT selection used 0x8109 except the 2011 2K at 0x800A. These are simulator controls, not operating instructions for an amplifier.

## Reproduce from c-lab

Use an empty results directory, the private image directory and the [existing lab environment](UNIFIED.md). The comparison reads the latest complete case files. Never mix partial runs.

```text
python switch_study.py IMAGES RESULTS/release 5 repeat silent post long
python input_study.py IMAGES RESULTS/inputs 5 driveidle driveop swridle swrop controlrf drivetx swrtx driverf swrrf counter
python after_ptt.py IMAGES RESULTS/after.csv
python cat_phase.py IMAGES RESULTS/phase.csv
python switch_report.py RESULTS
python cat_watch.py IMAGES RESULTS/results/watch.csv
python memory_roundtrip.py RESULTS/results/memory.csv
python -m unittest test_interlocks
python continuous_radio.py NEW_DIRECTORY 120
```

In release.jsonl the changes array contains ms, stage, RF1, RF0, RA7, RG14, K_OUT and expander words 0x20, 0x21 with bit 7 masked, 0x22. SPI tuples give ms, decimal tag, value. Input paths use step-relative ms and omit stage. In watch.csv the tuples give ms relative to release, frequency, timer stamp and armed flag. Blank watch rows lack the matched code signature. Empty warning times mean no sampled warning. The continuous run writes progress.csv and creates PASS.txt only after final database validation.
