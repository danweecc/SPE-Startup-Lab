# EFHW tuning at 50.100 MHz and across HF

See the [revised detector and contact study](../hardware/efhw-bridge/README.md) for the updated comparison and an important AUTO input compatibility finding.

Startup Lab v0.24.0 extends AUTO's search to 50–54 MHz. The gap above 30 MHz and below 50 MHz stays closed. Frequency routing and memory availability still apply. The estimator now accepts the larger normalized values on 6 m and the capacitor calculation uses unsigned arithmetic.

[Web walkthrough](../docs/WEB-LAB.md#watch-the-atu-search) · [Trial records](../hardware/efhw-6m/runs.csv) · [Paired summary](../hardware/efhw-6m/summary.csv) · [Detector limits](../hardware/efhw-6m/limits.csv) · [Previous study](EFHW.md)

## What changed

The [measured sweep](../web/sweeps/EFHW.s1p) interpolates to 37.93 + j44.05 Ω at 50.100 MHz, giving a bare SWR of 2.7344. All 37 AUTO profiles saved L code 3, C code 29, side 1 at 1.0645 SWR. Each used 23 probes, 44 network transitions and 98 individual bit changes. All 38 stock builds finished between 1.8083 and 1.8325. Paired median time was 14.904 simulated seconds for stock and 2.2925 for AUTO.

The study used 12 frequencies from the 5,001-point sweep. It ran 456 stock trials and 444 each for graphical and text AUTO. The February 2019 1.5K-FA has no AUTO counterpart. Its 12 stock trials appear only in the raw results and all-stock totals. Both AUTO versions agreed. Compared with the previous study, only the 74 AUTO trials at 50.100 MHz changed.

| Measure | Stock | AUTO |
|---|---:|---:|
| Completed in 444 paired cases | 350 | 333 |
| Reached SWR ≤ 1.50 in 444 paired cases | 185 | 333 |
| Median duration in 333 common completions | 10.768 s | 0.8225 s |
| Median network transitions in common completions | 187 | 14 |
| Median final SWR in common completions | 1.4601 | 1.0598 |

Across all 456 stock trials, 359 finished and 190 reached 1.50 or lower. The previous AUTO result was 296 of 444. Stock uses continuous drive through search exit and working relay codes. AUTO uses pulsed drive through journal commit and settled contacts. The times cover different procedures. The antenna sweep is measured, but the network, detector and timing are simulated. These noise-free tests do not establish real amplifier performance or safe operating limits.

## Why the high-SWR stops remain

Of 99 [stock identity cases](../hardware/admission-study/identities.csv), 55 require antenna SWR below 3.50 and 44 below 5.00. The AUTO table differs for identity 23 on 08_06_26_A.pk1, using 3.50 instead of 5.00. Even where the table permits 5.00, the [supervisor](supervisor.h) and [probe checks](scalar.c) independently stop at a corrected code of 350. Changing only the admission table would leave these checks in place. Drive, reverse power, weak signal and protection inputs can also stop a search.

At the simulated 5 W reference (AN2 code 112), [stepping nominal SWR](efhw_limits.py) by 0.01 gave the first code at or above 350 at 3.47 (1 case), 3.48 (15), 3.52 (10) or 3.53 (73). Detector compensation and integer rounding explain the spread in this model.

At 1.850, 3.600 and 5.357 MHz there were 110 bridge stops and one unavailable route on a 2011 2K-FA at 5.357 MHz. None saved a match. At 3.600 MHz the bare SWR was about 4.37. Seventeen paired stock runs completed but only reached about 3.88. This sample showed no stock match at or below 1.50 lost to AUTO's stricter gate. It does not rule out a useful match on other loads. The protection limits remain unchanged.

## Reproduce

Follow the [baseline environment instructions](EFHW.md#reproduce) with the current development images and v0.24.0 bundle. From c-lab, use a fresh OUT directory and supply the extra stock file separately.

~~~text
python efhw_bench.py PATH/13_02_19_B.pk3 OUT 8
python efhw_bench.py PATH/13_02_19_B.pk3 OUT 4 --bundled
python efhw_report.py OUT ../hardware/efhw-6m
python efhw_limits.py
~~~
