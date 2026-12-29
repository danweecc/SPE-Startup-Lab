# When a stale ATU selection reaches EEPROM

[Hardware reference](README.md) · [Stock firmware issues](STOCK-FIRMWARE-ISSUES.md) · [Switch timing](SWITCH-PERIOD.md)

**Manual SAVE can overwrite the right memory with the wrong relay codes.** In 13 of 37 original firmware builds, the selected row returned to the original frequency while the active L/C values still belonged to the adjacent row. Saving without an edit copied those values into the original row. Cold restart recalled them. The result was repeatable in the simulator.

## Affected packages

| Family | Package names |
|---|---|
| 1.3K-FA | 19_09_23_A_V3.pk2, 26_07_24_A_V3.pk2, 22_10_24_A_V3.pk2, 15_04_26_A_V3.pk2, 08_06_26_A_V3.pk2 |
| 1.5K-FA | 24_01_24_A_V3.pk3, 29_07_25_A_V3.pk3, 08_06_26_A_V3.pk3 |
| 1.5K-FA Taurus | 02_05_24_A_T.pk4, 28_03_25_A_T.pk4, 29_04_25_A_T.pk4, 08_06_26_A_T.pk4 |
| 1K-FA Taurus | 08_06_26_A_T.pk5 |

The earlier 36-build test used a fixture without a distinct adjacent value for the 1K Taurus. Its test record starts at 0x104F0, compared with 0x104B4 on the other affected builds. Seeding its actual record before boot explains the additional case. The older non-Taurus 1K is outside this study.

## Experiment and consequences

The [296 original application replays](bounds-study/stale-save.csv) used a virtual RF counter and two adjacent synthetic ATU records. Begin at 7.140 MHz with L=4 and C=22. Move to 7.160 MHz with L=12 and C=90. Return to 7.140 MHz either 10 ms before the expected first command or 160 ms after it. Times are relative to the measured control for that build. The early result depends on timing. These two points do not establish a universal wait time.

Release virtual drive and PTT and enter Standby. For the manual runs, select MANUAL TUNE through SET and exercise the original TUNE/SAVE path under a simulated 1.00 SWR indication. Compare the EEPROM before and after, including writes of unchanged bytes. The figures below are raw relay codes on the 13 affected builds.

| Action | Early return | Late control |
|---|---|---|
| SAVE without adjustment | 12, 90 | 4, 22 |
| L+ then SAVE | 13, 90 | 5, 22 |
| L+ then L− then SAVE | 12, 90 | 4, 22 |
| Automatic search, 10 W, 50 Ω | 2, 18 | 2, 18 |
| Automatic search, carrier removed at 350 ms | No write | No write |

The three manual cases issued three byte writes each, including the unchanged placement byte. Undoing a change returns to the values at menu entry. It cannot reconstruct a memory that was already stale on entry. Of the other builds, 23 saved the expected manual values. The 2011 2K build displayed TUNING and did not write during the manual test window, including 1.6 s after TUNE. Its manual-save result is unresolved.

All 37 completed the matched automatic test with the same result for both timings. The 2011 and 2016 2K builds selected 3,22 and the other 35 selected 2,18. [78 cold restarts](bounds-study/stale-verify.csv) covered the 13 affected builds, both timings, no-edit SAVE, automatic completion and carrier loss. All recalled the expected final bytes, including the incorrect manual saves. The carrier-loss cases retained 4,22. The automatic test covers one load and one abort timing. Other loads, banks, antennas and abort conditions remain unqualified.

For a replacement implementation, keep the desired row, applied relay generation and last verified EEPROM record distinct. Block SAVE while they disagree, including when entering the manual page. Preserve a recoverable copy of the original record. These experiments used disposable EEPROM and no real RF.

## Does stock firmware verify the selected filter?

In a separate [expander experiment](bounds-study/filter-disturbance.csv), the board stayed keyed at 7.140 MHz. Change only the virtual output latch after settling. On 31 smaller builds the filter word changed from 128 to 32. On six 2K builds the selector changed from 4 to 5. During the next 1.2 seconds none read the affected GPIO or latch registers and none restored the filter. RF1 stayed low and KIN and KOUT stayed asserted at the endpoint. The fixture held the detector inputs constant. This isolates a missing correction in this state. A changed RF response could still trigger protection, and expander readback cannot establish contact position.

## Event delivery and recovery

[Queue traffic](bounds-study/queue-traffic.csv) lists CPU, producer or consumer, return address, value, count and first time in microseconds. The stock store is at image offset 0x1850 and the consumer reads at 0x18C0. All 37 used CPU1 events 0x104 for ANT, 0x10B for POWER, 0x10D for OPERATE and 0x10A for OFF. ANT also queued 3. The trace records the caller return PC, which need not be the instruction performing the final action.

In [444 paired trials](bounds-study/queue-loss.csv) the fault arm substituted zero for the first matching halfword at consumption in virtual RAM. This deliberately simulates a missing event. It does not show that the real queue overflowed.

* All four key events appeared once without a retry in the observation window. POWER and OPERATE changed the control display. OFF displayed a remote-hold warning in the example 2021 1.3K fixture. The remote power source remained asserted. ANT had no distinguishable final display in this fixture.
* Removing event 3 on a 7.140 to 14.060 MHz change left a different filter from the matched control in **all 37**. At 1.2 s, 30 had RF1 low and seven high. This injected loss differs from the spontaneous timing problem in 13 builds.
* With reflected ADC codes raised to 165, ten builds produced event 0x15 in five seconds. After a dropped event, seven retried by 1.2 s. Three 1.5K builds first produced the event at 1.173 s and appeared delayed at 1.2 s. They were 29_07_19_A, 17_04_20_A and 17_04_20_E. [Five-second replays](bounds-study/queue-reflect.csv) confirmed a second event and RF1/KIN/KOUT of 1/0/0 on all ten. The other 27 did not generate this event under that stimulus. This says nothing about other protection paths.

The trace classifies these exercised events. The larger [byte-store inventory](SWITCH-PERIOD.md#scope-of-the-flag-inventory) still contains unidentified flags and pointer accesses.

## How much PA voltage might remain?

The [sensitivity sweep](bounds-study/residual-rail.csv) uses the 13 measured RF0 deassertion intervals. It applies the user-reported 1.3K idle voltages of 36.0, 44.1 and 50.3 V as scenarios across models. Bleed time constants of 300, 500 and 800 ms, capacitances of 5, 20 and 50 mF and additional currents of 0, 1 and 5 A are assumptions. Integrate dV/dt = −V/τ − I/C down to zero. The extra load starts at the RF1 release edge. The calculation omits converter hold-up, load-dependent bias, nonlinear drain current and the analog return delay.

From 50.3 V with bleed only, the first filter edge sees 30.37–41.63 V and the end of the 275 ms off command sees 20.11–35.67 V. The 5 A scenario spans 0–41.63 V at the first filter edge, since some profiles still inhibit bias. A supply-off command alone cannot demonstrate absence of RF at the contacts. These values are sensitivity estimates, not measured voltages.

## Experimental AUTO interlock

CPU2 checks paired AN1 and AN2 scans and reports bit 7 of the private safety reply. The experimental window is three distinct scans within two counts of virtual zero, with a 3 ms scan freshness limit. Taurus fixtures use 512 and the others use zero. Powered levels require rail qualification. A commanded-off supply may drain under supervision with low current so a protection trip can still return to receive. CPU1 checks the matching inhibit reply and recency before route and level changes and before moving the transfer pair. Existing RF checks remain necessary.

[All 37 virtual profiles](bounds-study/analog-veto.csv) held the transfer pair at 0 during a TX request and 3 during a return to RX with 20 counts of extra current. They completed both transitions after restoration. Both PTT inputs also ran the ordinary protection sequence. Thresholds are simulator policy and require physical calibration before any hardware interpretation.

## Reproduce offline

From c-lab with the normal simulator environment and prior destination, filter-sites and switch-period tables, supply the private firmware directory in place of LIBRARY. Build the autonomous pair before the final command.

~~~sh
python stale_save.py LIBRARY
python stale_save.py LIBRARY verification
python queue_traffic.py LIBRARY
python queue_loss.py LIBRARY
python queue_loss.py LIBRARY extended
python residual_rail.py
python analog_veto.py
~~~
