# EFHW tuning with the revised detector and relay model

Follow-up results are available for [v0.25.0 CPU1 with internal probe calibration](../efhw-cpu1/README.md).

[Open the interactive report locally](index.html) · [All trials](runs.csv) · [Paired statistics](summary.csv) · [Build comparison](profiles.csv) · [First probe](first-probe.csv) · [LCD trace summary](lcd.csv)

These are simulated results using 12 interpolated points from the [5,001-point EFHW sweep](../../web/sweeps/EFHW.s1p). No physical amplifier was tested. The stock transfer functions are inferred from the firmware, including a 40 m power conversion applied across bands. Real detector outputs and relay times remain unverified.

## Is the LCD missing changes?

On 08_06_26_A_V3.pk2 at 7.140 MHz and 5 W, the lower SWR field tracked the averaged meter within 1 ms. The fast search result changed far more often. The antenna-side meter is a separate measurement. See the [ADC and LCD paths](../STOCK-SWR.md).

| Load | Contact changes | Fast value changes | Stable LCD changes | Stable LCD range | Longest unchanged display |
|---|---:|---:|---:|---:|---:|
| [EFHW, equal scale](legacy-changes.csv) | 320 | 67 | 2 | 1.47–1.50 | 6.42 s |
| [EFHW, compensated](efhw-changes.csv) | 71 | 70 | 3 | 1.93–2.00 | 2.38 s |
| [30 + j30 Ω, compensated](manual-changes.csv) | 429 | 115 | 10 | 1.20–2.61 | 7.21 s |

The compensated EFHW network moved between 1.942 and 2.214. Several brief excursions disappeared in the two-block average. The stable LCD sequence was **1.98 → 1.93 → 2.00 → 1.93**. The manual load produced a much wider spread. There was no evidence of a stuck display in these runs. Differences from a real unit can also come from starting memories, load, bridge response, losses and switching transients.

The [full-search experiment](../../experiments/efhw_lcd.py) samples every 0.5 ms from the first active drive to search exit, including gaps when the placement relays switch. It compares the CPU1 mean word to LCD RAM and checks the four-digit field in the web raster. Each new stable reading appeared at every simulated poll phase tested at both 85 and 120 ms intervals. This is a sampling test. Actual browser stalls can still miss changes. A partially redrawn number can briefly combine old and new digits. The raw LCD counts include these, while stable counts use complete meter values. Contact changes include intermediate states and differ from commanded relay transitions in the paired study.

## Performance and compatibility

Across all 456 stock trials, 359 completed, 96 exited in state 12 and one had no verified route. Of the 359 common completions, 145 ended with different L/C or placement codes from the [earlier benchmark](../../c-lab/EFHW-6M.md). Overall 190 reached SWR ≤ 1.50 in both studies. Median duration changed from 10.768 to 10.632 simulated seconds. The earlier fixture used ideal equal-scale ADC inputs and working relay codes. Changes in the combined test cannot be attributed solely to relay timing.

For each of 37 paired profiles, the 12 frequencies used a fresh virtual board state with ANT1 and a nominal 5 W source. The 2019 February 1.5K has no corresponding AUTO profile. The 2011 2K lacks a verified 5.357 MHz route. Rows marked usable require a completed search at or below 1.50. Final SWR is recalculated from the settled network, independently of the display.

| Engine | Completed | Usable | Interpretation |
|---|---:|---:|---|
| stock | 350 | 185 | Revised calibrated detector and 5 ms operate / 3 ms release |
| shared | 0 | 0 | Bundled graphical AUTO on the same detector scale and relay timing |
| normalized | 333 | 333 | Same model with a simulator-only 5 W conversion before AUTO samples the ADC |
| bundled / auto | 333 each | 333 each | Original graphical and text AUTO fixtures, including 1 ms bounce |

**The v0.24.0 AUTO firmware is incompatible with the modeled stock ADC scale.** The stock model produces 39–55 forward counts at 5 W. AUTO's [supervisor](../../c-lab/supervisor.h) expects 100–122 on both forward channels during a qualified probe. All 443 initiated raw tests stopped with zero network transitions and zero EEPROM writes. The ordinary mismatch test predicted all 399 code 1032 trips at 2.5 ms. The other 44 tripped with 520 at 3 ms, consistent with the [probe amplitude check](../../c-lab/scalar.c). The first-probe CSV reconstructs the initial ADC stimulus from the load and profile. No trip threshold was changed.

The diagnostic conversion rescales the rounded AN0, AN2 and AN3 samples by 112 divided by the profile's nominal 5 W count. AN1 uses 112 divided by the corrected forward reference. This retains detector quantization. It is a fixed-power sensitivity test, not a firmware fix or an amplifier calibration. The standard AUTO runs reproduced the previous results exactly. Normalization changed the chosen network in 195 of 333 completed AUTO cases relative to the standard fixture.

In the 333 cases completed by both stock and normalized AUTO, median duration was **10.7725 vs 0.8225 seconds**, median transitions **193 vs 14**, and median final SWR **1.4601 vs 1.0533**. AUTO finished lower in 253 cases, stock in 56, with 24 ties at reported precision. At 21.200 and 24.920 MHz stock often reached a slightly lower SWR. At 7.140, 10.120, 14.200 and 50.100 MHz only normalized AUTO reached 1.50 or better. Stock used continuous drive to search exit. AUTO used short pulses through journal commit. The times do not cover identical procedures.

## Reproduce

Use the [baseline environment](../../c-lab/EFHW.md#reproduce) with the v0.24.0 bundle, matching development images, a fresh output directory and the additional private 2019 package. From the project root run the LCD study first, then run the benchmark and report from c-lab.

~~~text
python experiments/efhw_lcd.py
cd c-lab
python efhw_bench.py PATH/13_02_19_B.pk3 OUT 8 --bridge-study
python efhw_bridge_report.py OUT ../hardware/efhw-bridge
~~~

The report validates all 2,232 rows, rebuilds completed network SWRs, checks the baseline AUTO records and compares predicted protection outcomes against observed faults. No extra firmware is embedded in the HTML or CSV files.
