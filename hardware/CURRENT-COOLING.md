# PA current, cooling and the 90 °C MID plateau

**Offline simulation only.** The temperatures, operating points, gain and airflow below describe test fixtures. Do not use them as operating limits or drive recommendations for equipment.

[Follow the current reading from the ADC to protection and compare AUTO feedback](CURRENT-FEEDBACK.md)

## Why the LCD can sit at 90 °C

![Temperature traces and the 2020 LCD readout](../docs/images/mid-thermal.png)

With stock 30_09_20_D.pk2, the virtual amplifier held MID and approximately 900 W throughout a six-minute carrier. The LCD read 90 °C for 64 consecutive one-second samples from 179 through 242 seconds, then displayed 91 °C. The heatsink reached 90.61 °C at the end. This reproduces one way to see the reported behaviour. The exact build in the report is unknown.

The test used 7.140 MHz, ANT1, 50 + j0 ohms, 15 W simulated drive, open ALC and the original single-mass fixture. At 899.9 W, the fixed 55% model generates about 752 W of heat including 16 W of modeled overhead. Four virtual fans at 3,649 RPM give a conductance of 2 + 10 × 3649 / 4000 = 11.12 W/K. At 23 °C ambient the predicted equilibrium is about 90.65 °C. The sensor has a lag and the display rounds to whole degrees. No 90 °C display clamp is needed to explain this result.

| Stock 1.3K build | Run length | Observed behaviour from MID |
|---|---:|---|
| September 2020 D | 360 s | MID retained |
| November 2021 B and C | 360 s | Both peaked at 88.49 °C and showed LOW at 154 s |
| September 2022 A | 150 s | LOW at 68 s, peak 76.38 °C |
| April and June 2026 A | 150 s | LOW at 54 s, peak 76.39 °C |

The timestamps are first observations in [150-second runs](../evidence/carrier-plateau.csv) and [six-minute runs](../evidence/carrier-equilibrium.csv). The graph ends each trace when its run ends. See the separate [carrier timer study](CARRIER-THERMAL.md) for MAX.

## Sensor circuit and original firmware

The [2011 2K schematic](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf) shows this path.

1. Page 34 shows R4 and R5, each 10 milliohms, in parallel in the negative return. The ideal differential signal is 5 mV/A.
2. Pages 21 and 23 carry IPA1 and IPA2 to U15. R49/R80 and R81/R52 give 38.3 / 4.64 or about 8.25 gain. C17 and C40 are 470 nF. The ideal differential pole has an 18 ms time constant. R79 feeds the U16 voltage follower.
3. Page 26 routes IPA to CPU2 RB2/AN2. With a nominal 3.3 V reference and a 10-bit ADC the ideal scale is approximately 0.0781 A/count. The reference and tolerances matter. Equivalent shunts and amplifiers on the smaller boards remain unverified.

The [replay](../evidence/current-replay.csv) executes each original CPU1 voltage and current converter for all 1,024 input codes. It also locates the two raw readings in CPU2's SPI transmit routine. CPU1 AN2 is a separate RF detector.

| Profiles | CPU1 pre-trim conversion to tenths of an amp |
|---|---|
| 32 ordinary | floor((8064 × code + 5000) / 10000) |
| 5 Taurus | floor(8695 × max(code − 512, 0) / 10000) |

The [111 LCD observations](../evidence/carrier-current.csv) hold CPU2 AN2 at three injected values per build. A code of 300 produces 24.2 A before trim on ordinary builds, yet the stock screen typically shows 16.5 A on the smaller boards and 26.5 A on later 2K boards. This is why the stock simulator compensates for its profile trim before injecting the code. The replacement pair uses its own raw convention. Copying stock compensation alone into AUTO would change the meaning of its trip threshold.

In 34 builds, replay also verified a condition combining at least 120 pre-trim tenths with a forward value below 11 and, on some builds, an additional enable. It loads 3,000 into a timer. This low-forward check differs from AUTO's 600-count or saturated-channel guard. Empty fields identify builds where this test did not locate that sequence.

## Comparing the current models

With RF and PTT released, open **Hardware monitor** and set **PA efficiency** to **Output and voltage**. Select **Apply model**. The default remains **Fixed 55%** to reproduce earlier experiments. The optional supply fixture has its own current calculation.

The variable estimate uses a 0.68 peak, scaled by the square root of output divided by the family's maximum and by reference voltage divided by present rail voltage. Efficiency is capped at 0.68. A 0.5 A bias allowance applies with output. Heat uses modeled DC input less RF output. These assumptions have no physical calibration. No current is clipped to pass a test.

| AUTO profiles | Abrupt request | Fixed model trips | Variable model trips | Variable plus ramp trips | Final ramped drive |
|---|---:|---:|---:|---:|---:|
| 13 × 1.3K | 15 W | 0 | 0 | 0 | 15 W |
| 13 × 1.5K | 60 W | 13 | 0 | 0 | 45 W |
| 6 × 2K | 60 W | 6 | 6 | 0 | 34.7 W |
| 4 × 1.5K Taurus | 60 W | 4 | 4 | 0 | 35.5 W |
| 1 × 1K Taurus | 60 W | 1 | 0 | 0 | 60 W |

Each [fixed](../evidence/carrier-power.csv), [variable](../evidence/carrier-curve.csv) and [ramped](../evidence/carrier-ramped.csv) run also includes a 2 W control. Tests use the bundled AUTO pair, 500 ms observation windows and 0.5 ms sampling. Six 2K cases still present 687 counts at abrupt high drive. Four 1.5K Taurus cases saturate at 1023. Without measured transfer curves and independent protection limits these remain unresolved.

**AUTO test source** is an optional simulator feedback loop. While operating, it raises the requested source by 0.1 W per half millisecond until approaching 540 counts or 460 above center. It reduces the source by 0.2 W above target. Read the actual source on the monitor. Leave this option off for spike, ALC and protection testing. It changes the stimulus, leaves both guests unchanged and does not represent an SPE feature.

## Fan control

The [37-build map](../evidence/cooling-map.csv) joins CPU2 output-compare stores and comparison ladders with [up and down ramps](../evidence/carrier-ramp.csv) and [held temperatures](../evidence/carrier-hold.csv). Entries are command percentages for groups A/B. Firmware controls the commands. Absolute RPM, motor lag and cooling effectiveness are synthetic.

* All six 2K profiles use the shared output in this fixture. At 34 °C both groups were off, at 42 °C both reached 45% and at 38 °C on the return they still showed 45%.
* Seventeen builds use separate output compare readings. The 2015 smaller build uses OC2 for both groups. Baseline commands differ by revision.
* Thirteen newer profiles use paired control words identified through the capture handlers. Nine contain the 42/39 comparison pair. On those nine, B rises from 1% to 12.2% at 42 °C, stays at 12.2% through 39 °C on cooldown and drops to 1% at 38 °C. June 2026 pk2 CPU2 offsets 0x5630 and 0x564C compare those boundaries. The 1% command is below the simulator's motor start threshold.
* The other four paired profiles have different low-temperature behaviour. September 2023 pk2 also shows substantial initial transients. Use the per-build traces for those cases. A finite dwell cannot establish an exact threshold in every branch.

## Sustained AUTO operation

The [75-second runs](../evidence/carrier-soak.csv) used the locally compiled replacement pair on all 37 profiles. These were separate from the bundled abrupt tests. The simulated generator requested 2 W on the 1.3K and 12 W elsewhere for 60 seconds followed by 15 seconds of recovery. Variable efficiency, two thermal masses, nominal airflow, 23 C ambient and an open ALC cable were selected. The source ramp was off.

At 60 seconds 36 three-level profiles were inhibited pending release. They had first reached HOLD at 28, 34 or 39 seconds. The 1K Taurus stayed in transmit at FULL. By 75 seconds all profiles were back in receive at level index 1, meaning MID or FULL. The maximum sampled heatsink temperature was 60.60 C and estimated junction temperature was 86.64 C. No CPU fault bits appeared in 2,775 one-second samples. This test exercises the soft hold and recovery path. It neither sustains full RF output through a hold nor rules out unsampled transient events.

## Reproduction

Run from the repository root with the local firmware library, native simulator and current replacement images available. The scripts regenerate their corresponding data files. The chart script also uses matplotlib.

```sh
python simulator/rails_replay.py firmware
python tests/web_current_channel.py current
python experiments/cooling_map.py
python tests/web_power_onset.py curve
python tests/web_power_onset.py ramped
python tests/web_pa_soak.py plateau 08_06_26_A_V3.pk2 09_11_21_B_V3.pk2 15_04_26_A_V3.pk2 21_09_22_A_V3.pk2
python tests/web_pa_soak.py equilibrium 09_11_21_B_V3.pk2 09_11_21_C_V3.pk2 30_09_20_D.pk2
python tests/web_pa_soak.py soak
python experiments/current_chart.py
```
