# Display controls, IC5 capture and RF activity

[RF pickup mode, expired requests and the limits of silence detection](NO-ACK.md)

[Hardware reference](README.md) Â· [Stock firmware issues](STOCK-FIRMWARE-ISSUES.md) Â· [Original CPU1 and CPU2 timing study](SAVE-TIMING.md)

## Try the replacement display

Follow the [AUTO Full setup](../c-lab/INTEGRATION.md) with both requirements files installed. Rebuild the graphical guest if upgrading an existing checkout. From c-lab with the simulator and experiments modules on the Python path, run

```text
python -c "import build; build.build(watch=True,autonomous=True); build.build(watch=True,autonomous=True,graphics=True)"
python compare_panel.py --full --profile 7 --clocks -30 30 --events
```

Use **Contrast âˆ’ / +** and **Light âˆ’ / +**. The status line displays the output duty requested by the CPU1 firmware. These controls work with graphical AUTO modes only. The display tone curve is illustrative. The original raster and telemetry remain independent of these controls. Use **Load / reset** to restore defaults. The controls do not write EEPROM.

| Virtual CPU1 output | Startup compare | Step | LAB-only decrease / increase |
|---|---:|---:|---|
| RD1 / OC2 contrast | 2640 of 3200 | 80 counts | A8 / A9 |
| RD2 / OC3 illumination | 3200 of 3200 | 160 counts | AB / AC |

The [guest driver](../c-lab/hal.c) starts Timer3 with period register 3199 and both OC channels in mode 0x800E. Compare values saturate between zero and 3200. Nominal PWM frequency is 11.25 kHz at a 36 MHz peripheral clock. The [clocked pin model](../c-lab/mx_io.py) assigns CPU1 RD1 and RD2 independently of CPU2 fan outputs. The [panel](../c-lab/compare_panel.py) previews the compare settings directly to avoid sampling artifacts. Neither duty nor the preview specifies physical luminance. The 2K reference labels the illumination signal /ILL. Inversion and analog transfer on other boards remain unverified. These serial codes are exclusive to the simulator's replacement CPU1. Do not send them to stock equipment.

## CPU2 IC5 on RD12

[Per-build sample accesses and SPI reports](bounds-study/ic5.csv) Â· [Earlier duty sweep](ANALOG.md#cpu2-rd12--ic5)

The [new replay](../c-lab/capture_consumers.py) supplies consecutive 25% and 75% windows without resetting the peer between them. Each window injects 60 high-low-high triplets with TMR2 samples. The trace records CPU2 accesses to the sample RAM and count, and observes type 04 on SPI.

| CPU2 original applications | Result |
|---|---|
| 14_10_15_A_15s.pk2 and 31_07_18_C_15s.pk2 | 180 interrupts per window. Five count resets in the first, four in the second. Each window emitted its measured duty scaled to 2500 and 7500 respectively. The first value after a change can reflect the preceding window. |
| Other 29 smaller builds | 180 interrupts per window. Three sample writes in the first window and zero in the second. No reads of those sample slots, no counter resets and no type 04 observed. The four direct GP references to the count are in the capture handler. |
| Six 2K builds | No IC5 service. Type 04 carried zero with AN5 at zero. [AN5 provides the auxiliary measurement](PORTS.md#spi-message-04). |

The retained first triplet explains why interrupt counts alone overstate usable feedback. This looks like an unconsumed capture buffer in the 29 tested paths. No power, thermal or fan fault is established. A different operating path could consume it. The board source of RD12 remains unresolved and IC5 is not assigned to a fifth fan.

## RF observation without transmitter authority

The graphical AUTO status line shows the [observer](../c-lab/quiet_observer.py) result. It has no route into RF permission or the protection ISR.

* **Activity** means at least one PTT, detector input, active-low protection line or a valid changing TMR4 count.
* **Unknown** includes a closed divider gate, discontinuous samples, a processor restart, stale processor or SPI progress, a detected fault or an explicitly unavailable sensor. Positive activity takes precedence.
* **Qualifying** requires the first complete, open, stationary 500 Âµs interval with no positive indication. **Quiet evidence** requires a second consecutive interval. The observer checks that both processors and SPI have made progress together in the preceding 4 ms.

The simulation uses a zero baseline on AN0â€“4. Counter and detector failure flags are injectable test conditions. An unreported stuck-low detector can resemble quiet. SPI frame progress does not prove report freshness. A nonzero simulated counter frequency can produce activity even when virtual PTT is released. The observer cannot certify RF absence or safe switching.

## Stress and recovery

* [37 panel runs](bounds-study/panel.csv) sent 128 seeded display commands per build, 4,736 in total, under telemetry. The test checked duty limits, return to startup settings after CPU1 reset, no EEPROM changes, PTT, each detector, unavailable sources and simultaneous protection inputs.
* In a separate phase of each run, rapidly changing frequency and detector stimuli triggered the existing route protection on **all 37**. The first trip occurred after 18â€“91 stimulus steps. The virtual paths stayed inhibited. These are expected fault observations, not 37 uninterrupted operating runs. The first combined test also tripped during display changes. Separating the stimuli showed the route fault without further display commands. The phase trace below identifies the timeout path in every run.
* [Five extended runs](bounds-study/extended.csv) covered 18 keyed cycles per model family, 95 commits, 2,970 reports and 200.403 simulated seconds in total. Each ended with a seeded fault and reboot. The longest continuous run was about 42 seconds. These are repeated-transition tests, not overnight operating evidence.
* [Repeated interruption tests](bounds-study/restarts.csv) carried each recovered EEPROM into the next cycle. Each profile endured three cuts with a randomized programmed prefix on the target page. Recovery must match all bytes outside the journal. [The rollback tool](SAVE-TIMING.md#full-eeprom-snapshots-and-rollback) also restores the journal from an independent baseline.
* [Ordinary saves](bounds-study/stress.csv) and [185 interrupt comparisons](bounds-study/collisions.csv) retained the measured 293.6 and 360.3 Âµs peaks respectively. These modeled observations have the same limits as the earlier timing study.

## Endurance across 37 profiles

[Individual results](bounds-study/soak100.csv) · [Test sequence](../c-lab/init_soak.py)

All 37 replacement pairs completed 100 cycles each under independent processor clocks, with simulated temperature changes, CAT frames on both ports and timed EEPROM activity. Each cycle selected a frequency, exercised a settings save, entered OPERATE, keyed and released virtual PTT and returned to STANDBY. The harness checked the virtual contacts and inhibit signal, panel overruns, relay overlap and processor fault reports. It also checked for serial overflows.

| Measurement | Result |
|---|---:|
| Completed cycles | 3,700 |
| Commits including one initial tune per profile | 3,737 |
| Telemetry reports | 121,399 |
| Display flips | 128,525 |
| Simulated time per profile before reboot | 210.3335–235.8915 s |
| Combined simulated time before reboot | 8,214.773 s |

After the 100 cycles each profile received one seeded fault. The 14 drive, 6 SWR and 8 simultaneous line tests ended with CPU1 fault 8 and CPU2 fault 0. The 9 stalled fan tests ended with CPU1 fault 64 and CPU2 fault 4 (two cases) or 5 (seven cases). These are final raw fault masks. Single-line tests included an extra keyed check. All runs ended with the contacts open and inhibit asserted. Each saved EEPROM remained identical through the fault and the following 200 ms cold restart check, with no new writes or faults after restart.

The sum covers independent runs. No single session reached four minutes. The test provides repeated transition coverage and does not establish overnight stability or physical performance.

## Why the RF stress test trips

**Historical baseline.** The timings below precede the [independent foreground deadline and exciter matrix](RF-QUALIFICATION.md). The current firmware reports the fault at 100 ms on all 37 profiles.

The [panel replay](../c-lab/panel_endurance.py) samples CPU1 output 130 before and after each 500 µs step. All 37 [records](bounds-study/panel.csv) show REQUEST_RF (1) immediately before FAILED_RF (5). The first trip time is measured from the start of each simulation, including setup and display commands. The original twelve result fields matched the earlier replay for every profile.

In [guard_route](../c-lab/standby.c), REQUEST and VERIFY share a 100 ms deadline. The controller needs acknowledgement and 5 ms of continuous quiet before it can move to ROUTE. Losing confirmation during verification returns it to REQUEST without extending the deadline. The only failure transition from REQUEST is timeout. Losing confirmation during ROUTE or RELEASE would instead show phase 3 or 4 preceding failure.

### CPU2 confirmed inhibition but the exciter was absent

[Per-profile samples](bounds-study/route.csv) · [Read-only replay](../c-lab/route_timeout.py)

All 37 AUTO Full profiles reproduced every field of the earlier panel replay. This is the replacement CPU1 running against replacement CPU2 on 37 hardware profiles. It does not establish a stock SPE timeout.

* **Processor link.** In all 10,162 waiting samples CPU1 had a latched [CPU2 reply](../c-lab/safety_link.h) for inhibition (1008) and both inhibit bits (988 equal to 3). These are sampled states, not 10,162 independent messages.
* **Local sensing.** The [scan latch](../c-lab/local_board.h) at 151 combines AN4, AN0, AN2 and changes in the drive pulse count. It was clear in 8,849 samples. Each profile had a longest continuous clear run of 46–57.5 ms with peer confirmation, well above the 5 ms qualification interval. This alone cannot establish physical silence.
* **Exciter.** Word 129 stayed zero in the three source fields sampled. The [older harness](../c-lab/unified.py) can supply presence, acknowledgement and silence from a cooperating source. The AUTO pair used here provides no such source. CPU1 enables the guard internally but still requires bit 1 for source acknowledgement and bit 2 for source quiet alongside its peer and local checks. Both bits were absent throughout. Either missing bit prevents verification. Neither condition can be singled out as the only cause. No profile entered VERIFY.

The [guard](../c-lab/standby.c) tests elapsed time when called. The enclosing instruments routine can return earlier for reasons including an unavailable frequency, missing tuning window or invalid route. The 100 ms value is a threshold, not a scheduled trip. The sampled interval from first REQUEST to FAILED was 100–351 ms (35 above 100 ms). The replay does not count individual early return paths. The 500 µs samples describe state occupancy and include steps where the guard may not execute. The paths remained inhibited. Do not infer that a delayed fault indication allowed RF.

The replay leaves all permissions unchanged. A cooperating exciter would need its own independently verified acknowledgement and quiet signals. CPU2 confirmation alone cannot establish either.

## Repeat from c-lab

Use a private firmware directory for the IC5 replay. The other commands run with locally built replacement guests only. Use the LT-24064A1-603 and native simulator settings described in the [timing report](SAVE-TIMING.md).

```text
python capture_consumers.py FIRMWARE_DIRECTORY
python panel_endurance.py current-panel.csv
python route_timeout.py current-deadline.csv
python init_soak.py ../hardware/bounds-study/extended.csv --events --mixed --ids 0,2,4,6,25 --cycles 18
python init_soak.py ../hardware/bounds-study/soak100.csv --events --mixed --all --cycles 100
python repeat_recovery.py ../hardware/bounds-study/restarts.csv
python async_stress.py ../hardware/bounds-study/stress.csv
python save_collision.py ../hardware/bounds-study/stress.csv ../hardware/bounds-study/collisions.csv
python -m unittest test_bounds_study
```
