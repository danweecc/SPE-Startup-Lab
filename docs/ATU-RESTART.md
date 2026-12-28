# Recovering poor ATU matches

**Simulation only.** All results use virtual hardware, a stationary load and 10 W simulated drive. No firmware was flashed. The search comparison is host software with synthetic detector samples. The original firmware comparison runs both simulated PIC32s. The host policies are experimental and have no hardware interface.

## What changed

1. The existing C coarse search remains available. The new C function tune_actions uses the measured reverse/forward envelope ratio. Above 0.20 (SWR 1.5) it requests one retry. Above 1/21 (SWR 1.1) it otherwise requests refinement. Invalid readings abort. The host coordinates the calls.
2. retry_poor remeasures the incumbent, samples a 5 by 5 frequency-scaled grid on each capacitor side, then narrows the step around the best result. It rechecks the winner, retaining the incumbent on insufficient measured improvement. The retry has at most 112 search probes and three confirmation or rollback probes. Its score assumes steady forward drive.
3. After the optional retry the host checks again, allowing at most one 900 ms fine pass with 75 ms windows. It skips this pass for a good match.
4. The alternative scalar strategy takes three 75 ms measurements at bypass, series L, then L with shunt C. The existing scalar_fit solver estimates complex impedance using a nominal lossy network. It receives no load phase or actual component errors. The Python host ranks all 262,144 nominal L/C/topology combinations for the estimate, measures the chosen result for another 75 ms, and falls back to a full search on a poor or unavailable estimate. It uses the same conditional refinement. The exhaustive prediction is a host prototype. Its CPU cost on a PIC32 remains unknown.

## Matched replay

The [first study](ATU-STUDY.md) supplied original dual-processor measurements. The unmodified C coarse baseline reproduced all 580 reported SWRs. Every one of the 17 original misses reached at most 1.143 before refinement on retry. The zero-only trigger missed a new case at L=2 in the stress grid, g62_105 (18.05 + j35.12 ohms). SWR remained 1.661 after fine tuning. The final rule retries any poor measured match once. The earlier trigger's data is in zero-only.csv.

| 14.050 MHz synthetic grid, 240 cases | At most 1.2 | At most 1.5 | Worst | Mean seconds | Mean moves |
|---|---:|---:|---:|---:|---:|
| Original 08_06_26_A_T.pk4 |199|226|1.864|12.456|226.8|
| C coarse |226|236|3.816|3.372|70.7|
| C with retry before fine |230|240|1.437|3.440|72.2|
| C with retry and conditional fine |233|240|1.419|3.518|73.1|
| Scalar with fallback and conditional fine |240|240|1.156|0.369|4.8|

The original includes control time to state exit. Experimental seconds count observation windows, excluding host calculation, firmware overhead and physical switching. Moves count commanded changes, not contact wear. For the 200 TR0003 runs at 14.050 MHz both experimental policies reached 1.029258 every time. The scalar strategy used four moves and 300 ms of windows on each. The revised C path needed no fine pass on these loads.

## Additional checks

The host set contains 580 previous cases, nine TR0003 conditions, 120 strong-noise and 120 wider-tolerance grid cases, and 512 separate synthetic loads across nine bands. Groups overlap in load and noise sequences. Do not pool these as field success estimates. The original 140 deliberately selected repeats are separate in summary.csv.

- Of 1,341 host trials the revised method retried 41 and refined 119. The worst result was 1.419. The scalar strategy needed seven full fallbacks and 269 fine passes. Its worst final result was 1.387. Five fallbacks occurred in the 8% grid. A scalar-only implementation without verification would have left poor matches.
- On the 512 additional loads the original C coarse search missed 23. Both experimental methods finished all 512 below 1.5. Revised C had mean SWR 1.044 with 68.4 moves. Scalar had mean SWR 1.068 with 6.6 moves.
- The nominal detector uses 0.55 count noise and 1.5% correlated amplitude variation. Stress changes these to 1.25 counts and 5% and multiplies response time constants by ten. The default component deviations are within 3%. The wider grid uses another network realization within 8%. The 512 loads span 1.850 to 28.500 MHz, with different detector seeds and mixed tolerances. The 1.5 threshold is a study criterion.

## Original firmware by build

All 37 catalog entries ran the seven TR0003 frequencies below and two extra conditions at 14.050 MHz. Of 333 runs, 293 reached state 9 and 223 of these reached at most 1.5. All 40 state-12 exits showed zero relay transitions and zero EEPROM writes. These are separate from unsuccessful completed searches. The exact admission mechanism is not established by this test.

| MHz | Detector and components | State 9 | State 12 | At most 1.5 among state 9 |
|---|---|---:|---:|---:|
|3.610|Nominal|17|20|17|
|7.032|Nominal|37|0|37|
|10.106|Nominal|37|0|9|
|14.050|Nominal|37|0|27|
|14.050|Stress detector|37|0|26|
|14.050|8% components, different detector seed|37|0|16|
|21.010|Nominal|37|0|37|
|24.896|Nominal|37|0|37|
|28.318|Nominal|17|20|17|

At both affected frequencies all six pk1, all thirteen pk2 and 02_05_24_A_T.pk4 took state 12. All thirteen pk3, the other three pk4 and the pk5 reached state 9. The common host model scores are joined by stimulus in firmware.csv. They are shared predictions, not 37 separately compiled replacement firmware implementations. The host search does not reproduce firmware admission decisions. Preserve admission and protection logic in any future simulated integration.

## Reproduce

Use the Startup Lab development checkout with NumPy, pandas, its native helper and the input files from the first study. Use an empty NEW directory. FW is the private firmware directory, SWEEP is the TR0003.S1P path, OLD contains paired.csv, LIB is an absolute library path and the final numbers are worker counts. Replace the placeholders and quote paths. Example for Windows GCC:

~~~text
gcc -Wall -Wextra -O3 -shared -o LIB simulator/tuner_search.c
python simulator/atu_bands.py FW SWEEP NEW/bands 4
python simulator/atu_restart.py LIB SWEEP NEW/results.csv 4
python experiments/atu_compare.py OLD NEW SWEEP
~~~

Set SPE_TUNER_LIB to LIB before running python -m unittest test_atu_restart test_atu_study test_history test_catalog37 test_taurus. The bands command resumes completed files, so use a fresh directory if the sweep, firmware or model changes. The comparison validates coverage and reconstructs each terminal SWR from the codes. The offline chart shows the original 580 cases. Its maximum view uses the same two seeds at each point. The other workloads are available in the CSVs. The ZIP contains source additions for an existing Startup Lab checkout, without vendor firmware or the original sweep.

SERVERDMS independently reproduced all 60 compact grid records, including relay counts and exit times. The duplicate trials are excluded from the analysis. The two dedicated chats on that machine cover offline ATU experiments and regressions. The setup thread reported standing approval for these runs only. Platform permissions still apply.
