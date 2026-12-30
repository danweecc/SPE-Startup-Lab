# EFHW tuning with detector dynamics and radio foldback

**AUTO completed the same 370 searches as stock and brought all 370 to SWR ≤ 1.50.** Stock reached that threshold in 345 of them. AUTO used about one tenth the simulated time and commanded about one tenth as many network changes. Stock often achieved a better match on 40 m.

The [follow-up investigation](../efhw-search/README.md) replays all 38 stock builds at 7.025 MHz, compares a revised 40 m trim and extends the June 1.3K-FA comparison to 660 measured loads.

![Success counts and median duration by frequency](comparison.png)

| 5 W, 37 paired profiles | Stock | AUTO |
|---|---:|---:|
| Completed across 13 points | 370/481 | 370/481 |
| SWR ≤ 1.50 | 345/481 | 370/481 |
| Median final SWR, common completions | 1.070 | 1.051 |
| Median simulated time | 8.371 s | 0.8405 s |
| Median network changes | 135 | 14 |
| Lower final SWR | 74 | 230 |

There were 66 ties at reported precision. Across **all 38 stock builds**, 380 of 494 runs completed and 353 achieved SWR ≤ 1.50. The main matrix has 975 trials. Another 142 sensitivity checks and 38 stock power checks bring the total to 1,155.

## What changed compared with the earlier run?

On the original 12 frequencies across 37 paired profiles, the number of usable stock matches rose from 185 to 308 out of 444. The corresponding AUTO count held at 333. The gap narrowed from 148 to 25. Of those 25 stock results above 1.50, nine were at 7.140 MHz, ten at 10.120, two at 14.200 and four at 50.100. At 14.050 MHz the median stock duration fell from 23.364 to 13.823 simulated seconds. AUTO took 0.541 s.

At 1.850, 3.600 and 5.357 MHz neither system completed a search. Stock had 70 state 12 stops and 43 state 13 stops across 38 builds. AUTO had 110 bridge protection stops with no EEPROM writes. The 2011 2K-FA had no verified route at 5.357 MHz on either side. Compared with the earlier matrix, stock lost 17 completions at 3.600 MHz, all previously above the 1.50 threshold.

**Foldback can starve the tuner of carrier.** On both 29_04_25_A_T.pk4 and 29_07_25_A_V3.pk3 at 3.600 MHz the detector-only control completed at 1.0292. With the same noise seed and foldback, drive fell to 1.094 W and state 13 ended the search after 4.421 s. This result depends on the modeled transceiver.

## The 7.025 MHz case

At 5 W stock finished lower on 28 of the 37 paired profiles, with median SWR 1.0196 versus 1.0592 for AUTO. Both were usable on every profile. Stock took 5.972 s and AUTO 0.841 s at the median. At 15 W all 38 stock builds again reached 1.50 or better. Comparing 5 W and 15 W across all stock builds, 23 finished lower at 5 W, nine at 15 W and six tied.

The June 2026 1.3K-FA selected L=15, C=160, side 1 at 5 W and L=0, C=80, side 0 at 15 W. The respective final SWRs were 1.0196 and 1.4581. AUTO at 5 W selected L=14, C=162, side 1 and reached 1.0592. This experiment uses the matrix's CI-V band selection and activation sequence. The earlier web test used a different startup and timing sequence.

**The random seed matters.** With seeds 1–5 on this one 1.3K build at 5 W, stock reached 1.50 or better in 42 of 50 completed searches. AUTO did so in all 50. At 7.025 MHz the stock final SWR ranged from 1.0196 to 1.4581 and AUTO ranged from 1.0149 to 1.1037. A single run cannot rank small SWR differences reliably.

## How to read the results

[Interactive comparison](index.html) · [Full 5 W matrix](runs.csv) · [Frequency summary](summary.csv) · [Profile summary](profiles.csv) · [Earlier versus current](effects.csv) · [15 W stock runs](radio.csv) · [Controls](checks.csv) · [Seed sensitivity](seeds.csv)

The matrix uses the [5,001-point EFHW sweep](../../web/sweeps/EFHW.s1p) at 13 interpolated frequencies, with a fresh simulated state at each point. The original 12 points keep the [earlier comparison](../efhw-cpu1/README.md) comparable. The extra point is 7.025 MHz. The stock-only February 2019 1.5K-FA package has no AUTO profile. It contributes to the stock total and the power comparison, and is excluded from paired scores.

- **Stock** runs both vendor applications with a nominal 5 W continuous carrier. The radio sees the transformed impedance in standby. Above SWR 2.0 it reduces power according to the squared ratio of the threshold to actual reflection magnitude, with 2 ms attack and 50 ms recovery. Timing starts at the second activation action and stops at search exit. The simulator allows another 150 ms for settling before evaluating a completed search.
- **AUTO** runs the v0.25.0 graphical replacement pair with 5 W internal pulses, CPU1 raw detector calibration and the transaction journal. The external radio is absent during these pulses. Timing includes the save. The same algorithm runs on each hardware profile. No simulated relay movement overlapped a requested pulse.
- **Both** use 5 ms relay operate and 3 ms release assumptions, a lossless L network and the model-specific AN0/AN1 pickoff. Forward rise and decay are 151 and 486 µs. Reverse rise and decay are 69 and 312 µs. The detector adds 0.55 ADC count RMS noise on each channel and 1.5% common amplitude ripple with 6 ms correlation time. These are [model assumptions](../efhw-response/README.md). The 500 µs timestep limits transient fidelity. Seed 1 starts anew per trial. Different sampling schedules mean different portions of the noise sequence affect each search.
- **Success** means stock state 9 or AUTO saved with no fault, and a final network SWR ≤ 1.50. The report recomputes completed SWRs from the final L, C and capacitor side codes. These are independent of LCD averaging. Stock completions are search exits, without a restart and EEPROM readback. AUTO fault and no-search cases must have zero EEPROM writes. A low SWR in an aborted row does not count.
- **Medians** use common completions. Transition counts measure commanded network changes, not individual contact operations. Stock and AUTO timing cover different procedures and are simulated time, not a processor speed benchmark. State 12 is an early stop, state 13 indicates the [weak-carrier retry path](../ATU-TIMEOUT.md), and AUTO 1032 indicates bridge protection. No protection thresholds were adjusted.
- **Controls** repeat the June 2026 1.3K-FA using five seeds, including the main seed. They also compare the stock model with and without foldback using identical seed and detector settings on that build and selected frequencies on two 1.5K builds. The extra 15 W trials reproduce the reported nominal drive setting at 7.025 MHz on all 38 stock builds separately. Their minimum and maximum columns include positive power samples only.

These trials compare the complete systems in Startup Lab. The earlier baseline predates the eight-scan AUTO display meter, so timing shifts from baseline cannot be attributed solely to detector noise. The model has not been calibrated to a recorded radio power curve or a physical amplifier. The nominal settings are test inputs, not hardware recommendations.

## Reproduction

Use the [benchmark environment](../../c-lab/EFHW.md#reproduce) with the v0.25.0 graphical CPU1 and CPU2 development images matching the [bundle](../../c-lab/bundled/v0_25_0/manifest.json). Supply the additional private February 2019 build. From c-lab use a fresh OUT folder. Worker counts may be reduced.

~~~text
python efhw_bench.py PATH/13_02_19_B.pk3 OUT 12 --dynamic
python efhw_sensitivity.py OUT/checks 4
python efhw_radio.py PATH/13_02_19_B.pk3 OUT 3
python efhw_dynamic_report.py OUT ../hardware/efhw-dynamic
python plot_efhw_dynamic.py ../hardware/efhw-dynamic
~~~
