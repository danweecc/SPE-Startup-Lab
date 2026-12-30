# Why the SWR can stop changing during tuning

[34 stock trials](results.csv) · [74 AUTO trials](auto.csv) · [Baseline trace](baseline.csv) · [Combined trace](combined.csv) · [Earlier detector research](../STOCK-SWR.md)

The stock June 2026 1.3K-FA ran on ANT1 at 7.025 MHz. The [EFHW sweep](../../web/sweeps/EFHW.s1p) gives 50.985 + j33.430 Ω, or 1.917 SWR before tuning. The simulated exciter requested 15 W. This is a test fixture, not a recommended hardware drive level.

The [cross-build comparison](../efhw-dynamic/README.md) extends this experiment to 38 stock builds and 37 AUTO profiles.

## Why 4.224 seconds?

I sampled CPU1 every 0.5 ms. In the original fixed-drive run the LCD showed 1.46 from approximately 1.163 to 5.387 seconds. There were 106 network changes. The first 100 stayed within SWR 1.458–1.494. The larger excursion to 2.170 came near the end after a capacitor-side change.

CPU1 truncates each 96-sample block at +0x3A9C through +0x3B18. It combines two block means with integer shifts at +0x1661C and +0x16634. All 44 reflected blocks associated with the 22 successive 1.46 results truncated to 28. Forward remained 90, scaled to 148 in standby. The calculation is floor(100 × 176 / 120) = 146. The next block pair yielded 40 and 43 reflected counts, truncated to 41, with corrected forward 146. The LCD then followed the new 1.78 result within 1 ms. [Window calculations](windows.csv) include the surrounding samples.

## Sensitivity to the detector and radio

All searches reached stock state 9. Rows with noise or ripple show medians of five deterministic seeds. Other rows are single deterministic runs. Hold is the longest unchanged averaged meter value. Updates count value changes, excluding transient partial LCD redraws.

| Effect | Time (s) | Network changes | Meter updates | Hold (s) | Final network SWR |
|---|---:|---:|---:|---:|---:|
| Baseline | 9.153 | 229 | 18 | 4.224 | 1.463 |
| Response and decay | 9.153 | 229 | 18 | 4.224 | 1.463 |
| Foldback from 2.00 | 9.153 | 229 | 18 | 4.224 | 1.463 |
| Foldback from 1.67 | 9.106 | 243 | 19 | 4.224 | 1.452 |
| Independent ADC noise | 8.354 | 215 | 33 | 0.576 | 1.028 |
| Correlated envelope ripple | 8.354 | 213 | 35 | 0.576 | 1.020 |
| Noise and ripple | 7.179 | 161 | 28 | 1.152 | 1.365 |
| Both plus detector response | 7.978 | 194 | 32 | 0.576 | 1.104 |
| Full detector and 2.00 foldback | 7.649 | 167 | 31 | 0.576 | 1.104 |
| Full detector and 1.67 foldback | 8.260 | 207 | 35 | 0.576 | 1.020 |

The noise also changed which networks CPU1 visited. In [strong foldback, seed 1](strong.csv), the model reached 1.0196 at L=15, C=160, side 1 around 4.020 s. **Correction to v0.25.0** — The earlier report stopped one sample too early. The last active sample was 1.46356 at L=0, C=88, side 0. CPU1 then restored L=15, C=160, side 1. The settled result was 1.01960 and the three virtual EEPROM bytes were 0F A0 40. The original LCD history remains valid.

The corrected [results](results.csv) keep that last sample as before_exit and wait 150 simulated ms after state 9 before measuring final SWR. Each decoded record at 0x104A8–0x104AA must agree with the settled network. The first100 and last100 columns are the two fast endpoint scores in hundredths. The best_held column considers configurations held at least 20 ms with RF at the end. The table reports medians separately for each column. [Endpoint and sweep investigation](../efhw-search/README.md)

## Assumptions and limits

The [2011 2K-FA detector schematic analysis](../RF-CHAIN.md) distinguishes the filter-board meter from the separate antenna pickup. Its page 33 reference levels are 0.6 and 0.9 V at 90 W. The [pole calculation](../../simulator/detector_audit.py) at middle trim gives forward rise/decay of 151/486 µs and reverse 69/312 µs. We use these as first-order estimates on the compensated AN0/AN1 envelopes, retaining the 1.3K firmware-derived scales. A 500 µs simulation step cannot resolve the full sub-step waveform. The optional fixture adds 0.55 count RMS independent Gaussian noise and 1.5% common amplitude ripple with a 6 ms correlation time. It leaves the antenna bridge and protection thresholds unchanged.

The exciter in standby follows the transformed impedance. Above the chosen SWR knee it limits requested forward power by the squared ratio of knee to actual reflection magnitude. Attack is 2 ms and recovery 50 ms. The minimum nonzero power was 8.18 W or 4.60 W in the foldback-only runs. Operate isolates the radio from this assumed direct path. No transceiver model, physical detector calibration or matching video has validated these parameters. The default remains deterministic.

## Repeat

In the web lab, release PTT and RF. In Instruments under ATU search, select **Stock PA detector** and choose **Detector + foldback (2.0)**. Use the EFHW sample on ANT1, 7.025 MHz and 15 simulated watts. From standby start TUNE and supply the carrier. Use a fresh virtual EEPROM for comparisons. The graph shows the recent history of the modeled network, search result and averaged meter.

With the [benchmark environment](../../c-lab/EFHW.md#reproduce) run `python experiments/efhw_response.py hardware/efhw-response` in the project root. The seed 1 CSV traces record changed values. From c-lab run `python efhw_meter_test.py ../hardware/efhw-response/auto.csv` after building both AUTO variants. These separate AUTO tests use the internal 5 W pulse and deterministic raw bridge. Both display variants saved matches across all 37 profiles. They do not use the stock 15 W exciter fixture.

The [AUTO display meter](../../c-lab/display_meter.h) uses the last eight coherent scans, accumulating before ratio calculation and rounding to hundredths. It clears history on loss of both forward channels or a change of scale or mode. This affects telemetry and display only. The supervisor and tuner still use their own samples.
