# EFHW tuning comparison for v0.23.0

This is the baseline. Use commit 74299ac for the original runner. See the [v0.24.0 comparison](EFHW-6M.md) for 6 m support and current instructions.

Across 37 matched profiles, AUTO reached SWR 1.50 or lower in **296 of 444** cases. Stock reached it in **185 of 444**. The extra 111 matches came from 7.140, 10.120 and 14.200 MHz. The 38th stock image has no equivalent AUTO profile.

[Trial records](../hardware/efhw-study/runs.csv) · [Paired summary](../hardware/efhw-study/summary.csv) · [5,001-point impedance and ideal matching curve](../hardware/efhw-study/curve.csv) · [Original sweep](../web/sweeps/EFHW.s1p)

![Stock and AUTO median search duration and final SWR for the eight common frequencies](../hardware/efhw-study/results.png)

## What was tested

The NanoVNA-F Studio file contains 5,001 measured complex reflection coefficients from 1 to 60 MHz at 11.8 kHz spacing. All passed the passive-load check. The analysis evaluated every measured sample for nominal matching headroom. **Firmware ran at 12 selected frequencies**, interpolated in complex S11, including the four earlier reference points. The results describe these loads on one antenna. There are only 12 distinct stimuli, so the aggregate percentages should not be used to predict success on another antenna or across an entire band.

The simulator ran 456 original pairs covering all 38 stock package labels, 444 bundled graphical AUTO pairs and 444 development AUTO pairs. The two AUTO runs agreed on outcome, fault, time, final codes, SWR and relay transitions in all 444 cases. Count only one AUTO run per pair. The February 2019 1.5K-FA 13_02_19_B.pk3 completed 9 of 12 searches and reached 1.50 or lower on 5. Including it, stock completed 359 of 456 trials, with 190 at or below 1.50, 96 state-12 exits and one unverified route. Several labels share firmware or logic.

## Common completions

In all 296 common completions AUTO took less simulated time. The median per-case speed ratio was 12.7. Median time fell from 10.437 s to 0.823 s, median relay transitions from 178 to 14, and median final SWR from 1.310 to 1.050. Using a tolerance of 0.01 SWR, AUTO improved 224 cases, tied 72 and lost none. Counts include cases already below 1.50 before tuning.

| MHz | Bare SWR | Stock final | AUTO final | Stock s | AUTO s | Stock changes | AUTO changes |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 7.140 | 1.950 | 1.950 | 1.077 | 10.251 | 0.823 | 161 | 14 |
| 10.120 | 2.292 | 1.916 | 1.007 | 17.160 | 0.529 | 323 | 8 |
| 14.050 | 1.181 | 1.161 | 1.083 | 23.364 | 0.823 | 455 | 14 |
| 14.200 | 1.543 | 1.543 | 1.040 | 20.826 | 1.117 | 385 | 20 |
| 18.100 | 3.168 | 1.460 | 1.082 | 10.768 | 0.823 | 187 | 14 |
| 21.200 | 2.281 | 1.039 | 1.039 | 9.922 | 0.823 | 178 | 14 |
| 24.920 | 2.192 | 1.073 | 1.060 | 9.264 | 0.823 | 155 | 14 |
| 28.400 | 3.250 | 1.043 | 1.041 | 8.371 | 0.823 | 145 | 14 |

Each row shows medians over 37 matched builds. At 14.050 MHz the antenna was already below 1.50. A lengthy search there bought little improvement. At 7.140 MHz the stock median returned to the bare match. This result is sensitive to the [assumed capacitor orientation](../README.md#try-a-measured-antenna-and-recorded-panel-audio).

## Where the comparison changes

* **1.850 MHz** started at 15.69. All stock profiles exited in state 12. AUTO stopped on bridge protection. Even the ideal discrete network could only reach 4.93.
* **3.600 MHz** started at 4.37. Thirteen 1.5K-FA, three 1.5K Taurus and one 1K Taurus stock profiles completed, all at 3.883. The other 21 stock profiles exited in state 12. AUTO stopped on bridge protection on every profile. A nominal network solution near 1.006 exists in the model. The experiment leaves the protection settings unchanged.
* **5.357 MHz** started at 6.98. The 2011 2K-FA route could not be verified and its AUTO profile did not start. The remaining stock builds exited in state 12 and the remaining AUTO profiles reported bridge protection.
* **50.100 MHz** started at 2.73. All 38 stock builds completed at 1.808 to 1.833. All AUTO profiles returned INVALID before moving relays. [CPU1 scalar search](scalar.c) limits new searches to 1,800 through 30,000 kHz. Recall has a separate range. The nominal network can reach about 1.064. Real component losses and parasitics at 50 MHz are unverified.

## How to interpret the data

The [TR0003 fixture](TR0003.md#measurement-conventions) uses fresh virtual state, including seeded stock tuning memory near 7.148 MHz. Stock receives CI-V and checks the ANT1 route. Its continuous 5 W source starts with the firmware-specific TUNE/PTT order. Elapsed time runs from both commands present to state exit, with final SWR sampled 150 ms later. AUTO receives the counter input and uses 5 W pulses. Its time includes journal commit. Relay changes count changes of the commanded network during stock drive or throughout AUTO search. They cannot measure contact wear. The stock bridge uses working codes and AUTO uses modeled settled contacts. These are end-to-end comparisons with different stimulus timing. There was no added detector noise or tolerance variation. No physical amplifier was used.

A completed search is stock state 9 or AUTO saved. Usable additionally requires final SWR at most 1.50. A terminal SWR on an aborted trial is not a saved match. The CSV state field is the stock exit code or AUTO fault mask. AUTO 1032 means bridge SWR protection and 16 means INVALID in these trials. Each completed result was checked against the [nominal network](../simulator/plant.py) with side 0 at the source.

The curve CSV is a separate mathematical reference. For each of 128 series settings it checks the neighboring shunt capacitances for source placement. For each of 1,024 shunt settings it checks the nearest series inductance for load placement. With fixed conductance or resistance, minimizing the residual susceptance or reactance minimizes reflection. Exhaustive enumeration of all 262,144 combinations agreed at all 12 test frequencies. This reference ignores admission, protection, losses and frequency table limits.

## Reproduce

From c-lab, set PYTHONPATH to include ../simulator, ../experiments, the project root and c-lab. Build the native helper and development AUTO guests as in the development guide. Use SPE_FAST=native, a fresh output folder and the path to the extra stock package. The bundled run uses the v0.22.2 graphical and radio images shipped in Startup Lab v0.23.0.

~~~text
python efhw_bench.py PATH/13_02_19_B.pk3 OUT 8
python efhw_bench.py PATH/13_02_19_B.pk3 OUT 4 --bundled
python efhw_report.py OUT ../hardware/efhw-study
~~~

The runner resumes complete rows, so start a new OUT folder when changing images, sweep or fixture. The report validates all profile and frequency pairs and reconstructs completed SWRs from the network codes.
