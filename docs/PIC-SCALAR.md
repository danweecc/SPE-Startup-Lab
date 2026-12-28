# Three-reading ATU estimator on the virtual PIC32

Use the fixed-point path for further simulated trials. Its median software cost for estimating R+jX was 344 executed MIPS instructions versus 3,875 with software floating point under reference calibration. The two methods differ by 0.024 ohm in median absolute complex error. The 75 ms detector windows dominate the experiment.

**Simulator only.** No physical PA, RF, programmer or firmware upload was used. The replacement guest holds PA permission off. It writes only a private virtual scratch record. This is not deployable amplifier firmware. The original safety limits, real detector transfer function, relay settling and factory calibration remain hardware-dependent.

## Method

[match.c](../c-lab/match.c) contains two C implementations of the same three-reading inversion. Each receives three reverse/forward ADC ratios, the normalized probe reactance and susceptance, and residual shunt susceptance. Inputs are scaled by 10,000. R and X are returned in 50-ohm normalized units scaled by 10,000. No input is the unknown antenna impedance. The integer implementation uses Q12 intermediates and 32-bit arithmetic. The float version links Zig software arithmetic for MIPS32r2. The CPU1 build includes only the integer path. Both use the same integer matching routine.

For a normalized impedance r+jx and a known added series reactance t followed by shunt susceptance b, the measured magnitude p gives

    2 (1+p^2)/(1-p^2) = [(1+b^2)(r^2+(x+t)^2) - 2b(x+t) + 1] / r

Evaluate this at bypass, series only, then series with shunt. Subtract the equations to eliminate the shared quadratic term. The bypass includes the modeled 5 pF residual shunt. The inversion is approximate for lossy components. Degenerate or out-of-range inputs are rejected.

The matcher solves the low-pass L network in both orientations. For the series-first solution choose a net reactance of sqrt(r(1-r)), where feasible. The shunt-first solution uses normalized conductance g and sqrt(g(1-g)). Only feasible positive components are used. Add axis projections and round to relay codes using the actual nominal capacitor weights. This gives at most four seeds instead of enumerating 262,144 settings. The ADC verifies the result. An inferred impedance can be inaccurate even when the final measured match is good.

## Isolated MIPS benchmark

[fit_bench.py](../c-lab/fit_bench.py) compiles a separate ELF and counts execution with Unicorn instruction hooks including the arithmetic helpers. The same three ADC ratios are replayed for both methods. The isolated kernel uses the simulator's MIPS architecture without peripheral scheduling. Counts are not CPU cycles or measured hardware latency. Software division, pipeline stalls, interrupts and flash waits cannot be timed from them.

| Probe model | Arithmetic | Cases | Median instructions | Median error in ohms |
|---|---|---:|---:|---:|
| Nominal | Integer | 1341 | 344 | 1.916 |
| Nominal | Float | 1341 | 3876 | 1.876 |
| Reference | Integer | 1341 | 344 | 0.789 |
| Reference | Float | 1341 | 3875 | 0.765 |

Analytical relay selection added a median 2,544 instructions with reference calibration. The 11.3-fold reduction applies to estimation alone. The isolated best_seed column scores the best candidate offline and is not the integrated result. The largest calibrated integer error was 57.35 ohms. Never trust a calculated setting without a fresh measurement.

## Virtual calibration

At each test frequency the host substitutes a virtual 50-ohm reference in the same component realization, with a different noise offset. It measures the L-only and C-only responses in separate windows. A bounded one-dimensional search per response uses the nominal lossy circuit including contact resistance and stray C to infer effective probe coefficients. Only these coefficients enter CPU1 through virtual mailbox indices 24 and 25. Zero in both selects nominal values. The host never supplies antenna phase, the matching solution or the final relay commands.

This calibrates the two probe combinations. It does not identify each relay, measure stray C independently, or change SPE calibration. An earlier ideal-reference conversion ignoring residual shunt effects actually made the median error worse. The reference procedure assumes the same network and known nominal losses. Its setup time is excluded from tuning time.

## Paired replacement firmware

[paired_fit.py](../c-lab/paired_fit.py) selects virtual tune mode 3. Original experimental modes 1 and 2 remain available. The replacement CPUs exchange SPI status and CPU1 checks the peer, PTT, frequency and protection state. CPU1 commands the virtual I2C expanders. The harness decodes the commands, updates the RF network and supplies ADC counts every 0.5 ms. Each window allows 15 ms to settle and averages 60 readings at 1 ms intervals. A good seed goes to confirmation. Other cases use the existing bounded neighborhood search and recheck. An unacceptable result returns to the initial setting and is not saved if still unacceptable. Successful tests verify scratch bytes 0x300 through 0x302 and check that all other EEPROM bytes are unchanged. This proves neither persistence in the SPE ATU map nor hardware timing.

| Per 1,341 stimuli | Nominal | Reference calibrated |
|---|---:|---:|
| Early protection exits, no writes | 178 | 178 |
| Completed and verified | 1163 | 1163 |
| At most 1.2 | 1160 | 1162 |
| At most 1.5 | 1163 | 1163 |
| Worst completed SWR | 1.330 | 1.221 |
| Mean active time | 587 ms | 525 ms |
| Median active time | 375 ms | 375 ms |
| Maximum active time | 2325 ms | 2325 ms |
| Mean changes after initial setting | 5.85 | 5.03 |

The calibrated run completed 994 searches in five windows and 1,034 in under a second. All 200 TR0003 runs at 14.050 MHz took 375 ms, averaging 1.035 calibrated SWR. Times begin at the first applied probe. The assembly uses three acquisition windows, a candidate and a confirmation for the fast path. Reapplying a setting is not counted as a change. The conservative 3.5 antenna guard rejects high mismatch independently of the estimator. The repeated synthetic and measured cases in [the prior comparison](ATU-RESTART.md) are descriptive, not independent field probabilities. This guest uses the small-board bench and its own bounded local search. It is not the exhaustive host predictor, the host coarse fallback or 37 replacement firmware builds.

## State 12 in the vendor applications

[admission37.py](../experiments/admission37.py) loads the local packages, boots hardware-identity fixtures on the dual simulator and runs the original state-zero tuner decision with antenna SWR values of 349, 350, 499 and 500 hundredths. These four boundary injections isolate the comparator from ADC noise. The accept column lists the four branch outcomes in order. Equality rejects. The separate full ADC runs in the previous study confirm state 12 without relay changes or EEPROM writes on both high-mismatch TR0003 samples.

- Across 118 boot fixtures for 37 labels, 24 labels changed limit with the simulated identity. The 37 default fixtures split 20 at 3.50 and 17 at 5.00. Some default fixtures use an erased identity. Do not assume the default identifies a physical unit.
- Every tested 2K-FA fixture used 3.50. On the 1.3K-FA the first-series identities used 3.50. Some earlier code also used 3.50 for later identities. On the 1.5K-FA, identities 15 and 42 used 3.50 while 25, 35, 44 and 46 used 5.00 where tested.
- For 1.5K-FA Taurus identity 61, May 2024 used 3.50 at compare offset 0xD4BC. March and April 2025 already used 5.00 at 0xD740, as did June 2026 at 0xD4D8. The change is therefore present by March 2025. The available images cannot date it more precisely. The 1K Taurus fixture used 5.00. This does not cover the older 1K-FA.

This is the tuning admission limit, separate from the PA SWR warning or protection threshold. No guard has been relaxed in the replacement code.

## Reproduce

Run from tools/startup-lab with the c-lab toolchain installed, NumPy, Unicorn and the previous study's dependencies. Substitute absolute paths for SWEEP (TR0003.S1P) and FW (private library firmware folder). Leave the default guest build in place during a paired run. The tests rebuild the guests.

~~~text
python c-lab/fit_bench.py SWEEP verified.csv
python c-lab/paired_fit.py SWEEP verified-pairs.csv 4
python experiments/admission37.py FW series.csv
cd c-lab
python -m unittest test_c test_fit
~~~

The study ZIP contains these tables and source changes for an existing development checkout. It excludes firmware images, toolchains, executable guests and the original sweep.
