# AUTO carrier timers and thermal supervision

Use this work only in the simulator. The thermal constants, current estimates and soft limits are provisional. No measured temperature or fan log was available. The [stock comparison](CARRIER-THERMAL.md) describes the original program pairs.

The follow-up [current and cooling study](CURRENT-COOLING.md) compares two efficiency models, includes original processor traces and explains the 90 C observation.

## Reproduce the experiment

In Firmware manager choose **current** before staging **AUTO LCD** and **AUTO radio**. Select the board profile and program the virtual pair. The experimental shortcut still selects bundled v0.21.3, which predates these controls in CPU1. With PTT and RF released, choose **Junction + heatsink** under Hardware, enter ambient temperature and airflow, then select **Apply model**. The original single-mass model remains the default. The web controls work with a stock or AUTO pair.

## Why POWER appeared on 24 profiles

The [74 onset captures](../evidence/carrier-power.csv) sampled the bundled pair every 0.5 simulated ms through the first fault or 500 ms. All 37 passed at 2 W. With a 7.140 MHz matched synthetic load, the higher-drive cases split as follows.

| Profile | Count | Drive W | CPU2 current ADC sent to CPU1 | CPU1 outcome |
|---|---:|---:|---:|---|
| 1.3K | 13 | 15 | 582 | Below 600 |
| 1.5K | 13 | 60 | 679 | POWER |
| 2K | 6 | 60 | 754 | POWER |
| 1.5K Taurus and 1K Taurus | 5 | 60 | 1023 | POWER at ADC saturation |

CPU1 received CPU2 AN2 through SPI slot 34. The regulated supply command was active, the voltage reading in slot 33 stayed at or below 50.3 V and CPU2 reported no fault at onset. CPU1's own AN2 measures forward amplitude.

The model estimates current as forward watts divided by (0.55 times rail voltage). At 0.08064 A per count the ordinary guard corresponds to 48.38 modeled amperes. On the centered channels the 512 offset leaves only 511 positive counts at 0.08695 A per count. Even the simulated 1K reached saturation. The existing trip remains enabled. Resolving this requires independent current and detector calibration. These numbers do not establish real amplifier limits.

## What changes during transmit

[CPU1 rules](../c-lab/derating.h) use the [default profiles](auto-qualified/profiles.csv). Hardware identity overrides remain unverified. CPU1 squares the forward amplitude, rounds after scaling by 512, then applies an exponential mean with a nominal 16 ms time constant. A sampled zero, leaving transmit, a level change or a service gap over 2 ms clears history. A below-threshold mean restarts timing.

* The MAX comparisons span 1,050 to 2,050 W and 3 to 480 seconds. Only 13_08_20_D.pk1 also applies the 1,120 W rule at MID. The May 2024 Taurus limit exceeds the 2,044 W ADC range. The 1K Taurus has no timed rule.
* Temperature counts 187 and 212 impose MID and LOW ceilings on three-level profiles. They clear at 177 and 201 respectively. The two-level 1K Taurus drops to HALF at the second threshold. Cooling never raises the selected power. CPU2 retains independent emergency protection at 225 counts.
* A reduction inhibits the PA and displays a warning. Release the virtual PTT and RF. AUTO waits for the quiet checks before changing level. Stock can change level during a continuous transmission. On the 2K, MAX reduction parks the transfer relays, requests supply off and waits for CPU2 off confirmation and measured voltage below 3 V. The original settle deadline remains in force.

The [staged tests](../evidence/carrier-staged.csv) injected temperatures at light drive. They covered 36 warm reductions, 37 hot reductions and 37 hard trips. The first observed selector change after release took 1.20 seconds for most reductions and 3.15 seconds for all six 2K MAX reductions, sampled every 50 ms. The [six newer 1.3K pairs](../evidence/carrier-steady.csv) also passed a 1.9 second interrupted transmission followed by a fresh sustained carrier. The longer timers were exercised in host C tests. This does not demonstrate stock timing parity.

## Thermal assumptions and future logging

The single mass stores 500 J/K. The optional model splits it into a 40 J/K junction coupled at 32 W/K to a 460 J/K heatsink. Only the heatsink feeds the simulated sensor path. Heat rejection is 2 W/K plus 10 W/K times fan cooling demand and the airflow multiplier. A multiplier of zero retains passive loss. Switching back merges the temperatures by stored energy. The displayed junction value is an estimate.

In the [four cooling traces](../evidence/carrier-cooling.csv), stock June 2026 1.3K firmware reduced MAX to MID in every run. The simulated source stopped at 15 seconds. With two masses and nominal airflow the sink rose from 45.04 C at release to 46.28 C three seconds later as the junction cooled from 66.83 C to 48.48 C. The second fan pair stayed stopped in that trial. In the single-mass run both fan pairs were turning at release. This sensitivity is a reason to measure the real response before choosing a new default.

| Model | Airflow multiplier | Sink at release (C) | Sink after 15 s of cooling (C) |
|---|---:|---:|---:|
| Single | 1 | 46.58 | 44.11 |
| Two masses | 0.5 | 45.22 | 45.63 |
| Two masses | 1 | 45.04 | 45.11 |
| Two masses | 2 | 44.69 | 44.12 |

For a future passive log, record model, series, firmware, ambient near the intake, placement, clearance and ventilation. Use a common elapsed clock for PTT edges, power level, actual forward and reflected power, displayed temperature, fan state or measured RPM per pair and warnings. Mark missing readings as unknown. Include idle and cooling intervals if available. Compare runs under similar airflow and hold back a separate run to check the fit. A single heatsink trace cannot uniquely identify junction temperature.

## Repeat locally

Run from the repository root after building both AUTO images and the native simulator. The web tests need the local firmware library and regenerate the linked CSV files.

```sh
python tests/thermal_fixture.py
python -m ziglang cc -O2 -UNDEBUG c-lab/test_derating.c -o c-lab/build/test_derating
./c-lab/build/test_derating
python tests/web_thermal_trace.py
python tests/web_power_onset.py power
python tests/web_derating.py staged
python tests/web_derating.py steady 21_09_22_A_V3.pk2 19_09_23_A_V3.pk2 26_07_24_A_V3.pk2 22_10_24_A_V3.pk2 15_04_26_A_V3.pk2 08_06_26_A_V3.pk2
```
