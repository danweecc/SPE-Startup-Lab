# ATU search at 14.050 MHz

**Recommendation for the simulator** Keep the coarse search as the baseline. Test a bounded second search starting away from L=0 when the measured match is poor. Preserve and recheck the incumbent. Use a short optional fine pass for close calls. Longer observation alone did not fix the large misses. The restart is a proposed experiment and has not been validated.

## What happened

Original means the simulated dual PIC32 pair executing 08_06_26_A_T.pk4 (1.5K-FA Taurus). C means the host build of the experimental tuner_search.c. All 580 original runs reached state 9 before the 120 s cutoff. This is one build, one frequency and one RF plant. The figures describe this experiment only.

| Trial group and search | At most 1.2 | At most 1.5 | Worst SWR | Mean seconds* | Mean transitions |
|---|---:|---:|---:|---:|---:|
| TR0003 original |104/200|118/200|1.851|11.317|193.8|
| TR0003 C coarse |200/200|200/200|1.029|3.682|77.3|
| Grid original |199/240|226/240|1.864|12.456|226.8|
| Grid C coarse |226/240|236/240|3.816|3.372|70.7|
| Grid C fine 47 ms |229/240|236/240|3.785|3.811|78.8|
| Grid C fine 75 ms, 900 ms cap |229/240|236/240|3.785|3.968|77.4|
| Grid C fine 75 ms, 5 s cap |229/240|236/240|3.785|4.078|78.9|
| Grid C fine 250 ms |229/240|236/240|3.785|5.733|78.9|

*Original time runs from both virtual controls asserted through state exit. C time counts modeled probe and return windows only. It excludes firmware entry, control and memory overhead. These figures cannot establish an end-to-end speedup. Transitions count changes of commanded configurations, not physical wear. Thresholds are analytical cutoffs, not firmware limits.

### A short search can leave a poor match

TR0003 is 82.8145 + j27.4115 ohms here, bare SWR 1.921. With seeds 701 through 900, the original took 7.764 to 15.237 seconds (median 11.665). The 82 misses averaged 9.67 seconds versus 12.46 for the 118 successes. Among misses the lowest active-search SWR observed was 1.5454. At the sampling resolution the firmware never found a passing setting in those runs. C always reached the network minimum at L=10, C=60, side=1. Further refinement gained nothing here.

### A long search can succeed

The 120 synthetic loads use reflection coefficient magnitudes 0.15, 0.30, 0.45, 0.55 and 0.62 every 15 degrees, each with seeds 701 and 702. All 16 grid runs over 20 seconds were in the positive-reactance sector from 75 to 150 degrees of reflection phase. Six grid runs finished in under 10 seconds above 1.5. At 13.61 + j19.39 ohms the original took 29.572 and 31.452 seconds. In follow-up seed 1207 it took 32.157 seconds, with 646 transitions and 395 returns to previously seen configurations, ending at 1.1223. Repeated visits alone do not demonstrate a loop.

All grid loads had an attainable SWR below 1.143 in the model. Three original grid results were more than 0.05 above optimum with no improving immediate L/C neighbor on the same side. These were g45_-75 seed 702 and g62_-60 both seeds. This is a local test on the final code, not proof of the firmware's stopping rule.

### Where C needs work

The four main C misses were g55_45, g62_45 and g62_105 on 701, and g62_165 on 702. The original passed all four. At 60.64 + j86.37 ohms the original reached 1.0404, C stopped at 3.8161 and 75 ms refinement reached 3.7848 against a 1.0368 optimum. Average performance hides this risk.

Seven deliberately selected loads were rerun with seeds 1201 through 1220. Keep this diagnostic sample separate from the grid. Counts below are **above 1.5 out of 20**. Each fine schedule left the same number of misses.

| Load | Ohms | Original misses | C misses | Median original seconds |
|---|---|---:|---:|---:|
| g30_30 |79.77 + j26.30|7|0|11.76|
| g55_45 |66.47 + j74.12|0|0|5.20|
| g55_90 |26.78 + j42.23|8|0|15.05|
| g62_45 |60.64 + j86.37|0|1|10.04|
| g62_105 |18.05 + j35.12|2|12|16.13|
| g62_135 |13.61 + j19.39|0|0|28.63|
| g62_165 |11.92 + j6.21|0|0|15.17|

All 17 C coarse misses across both groups ended with L=0. At g62_105 the 12 follow-up failures used C=94 through 100 after 64 or 65 probes, below the 112-probe cap. Seed 1202 reached the optimum L=10, C=144, side=1 after 95 probes. Extending the fine window from 47 to 250 ms cost 1.92 s on average on the grid and reduced mean SWR by only 0.00024. A different coarse starting point is a stronger candidate than longer averaging.

## Method and limitations

- Virtual RF only. Use a fresh checkpoint after CAT selection for each original run. Fixed 10 W, default source mapping, 50 ohm reference and Network component seed 701. No hardware interaction, no USB or serial output and no live tuning instructions.
- Nominal virtual detector with 0.55 ADC count noise and 1.5% correlated amplitude variation, clocked at 0.5 ms from first RF. Seeds select offsets in a cyclic deterministic buffer. Samples can overlap. These are descriptive results, not independent field probabilities. The policies see different trajectories even with the same starting noise.
- C starts at (0,0,1), uses 47 ms coarse windows and skips the first 15 ms of each window. Each fine schedule starts from a copy of the same coarse result and detector state. The C plant applies the requested network immediately. Physical relay motion, RF transients and detector calibration remain uncertain.
- Original SWR is scored after 150 ms settling before virtual PTT release. Scores use underlying network SWR. The search sees simulated readings only. The separate reference enumerates 128 x 1024 x 2 codes per load, including modeled losses. It is not a hardware feasibility certificate. Revisits equal transitions plus one minus distinct observed configurations.

## Replay from Startup Lab

Use the development checkout and native helper described in [FLEET.md](FLEET.md), NumPy, a C compiler and your own matching package. Replace PKG with its quoted path, LIB with an absolute library filename, and use empty result directories. The example uses Windows GCC. On macOS use a dynamic library build with the appropriate filename.

~~~text
gcc -O3 -shared -o LIB simulator/tuner_search.c
python simulator/atu_batch.py PKG study/local --workers 4
python simulator/atu_merge.py study
python simulator/atu_policy.py LIB study/policy.csv 4
python simulator/atu_confirm.py PKG LIB followup 4
python experiments/atu_report.py study followup
python -m unittest test_atu_study
~~~

For multiple hosts use the same checkout, package, prefix and weights with a unique zero-based index per host. This example assigns the second of four equal slots. Run each host in its own directory.

~~~text
python simulator/atu_batch.py PKG worker --workers 4 --weights 1 1 1 1 --index 1 --prefix g
python simulator/atu_merge.py worker --export host2.json
~~~

Copy each finished receipt once into study, keeping worker directories outside it. Run the TR cases once with --prefix tr- and default weights. Repeat a worker command to resume. Once workers have stopped, use the following to allocate all outstanding cases locally and merge.

~~~text
python simulator/atu_merge.py study --fill PKG --workers 4
~~~

Weights allocate work deterministically. Transport and deciding when to reclaim absent hosts are manual. Each completed original case gets an atomic checkpoint. Duplicate, missing and unknown cases fail the merge. New exports carry a fixture and package token. Legacy compact arrays used in this run omit the token and are checked by case and terminal network score. Keep the same source revision throughout. Use fresh folders after changes. The C policy output requires a new file.

DANIELWEE ran 320 main cases including the 60 reassigned from SERVERDMS, SER10 ran 60 and Daniels-MacBook-Pro ran 60. DANIELWEE ran the follow-up and host C policies. This is not a host speed comparison.

Open chart.html offline. The main chart compares seeds 701 and 702 for consistency. Click TR0003 for all 200 trials. Choose Follow-up maximum for the seven extra loads. paired.csv joins the selected policies, summary.csv groups all schedules, stock.csv and policy.csv cover the main runs, and followup.csv and followup-policy.csv cover targeted tests. The source overlays require the rest of Startup Lab.
