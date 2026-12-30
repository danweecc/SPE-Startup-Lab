# Which match does SPE keep?

**At 7.025 MHz the 1.3K-FA restored the 1.0196 match in the disputed run.** The earlier v0.25.0 web test reported 1.4636 because I sampled the relay contacts just before CPU1 returned to its preferred network. I corrected the [web test and results](../efhw-response/README.md). The separate [38-build comparison](../efhw-dynamic/README.md) already allowed 150 ms for the contacts to settle.

[Open the offline band explorer](index.html) · [Full sweep](points.csv) · [38 stock replays](held.csv) · [37 AUTO profiles](profiles.csv) · [Search controls](controls.csv)

All timings below are **simulated**. The loads are measured, but the network, detectors, contacts, power sources and radio responses are models. These results have not been qualified on hardware. Power levels are test inputs only.

## 7.025 MHz, ANT1, EFHW

In the [15 W web trial](../efhw-response/strong.csv) the modeled radio reduces power above 1.67 SWR. The seed is 1. The untuned load is 50.985 + j33.430 Ω. [The last few milliseconds](restore.csv) distinguish CPU1's working settings from the simulated contacts.

| Time (ms) | Observation |
|---:|---|
| 4,019.5 | L 15, C 160, side 1 gives 1.0196. |
| 5,472 | CPU1 has recorded the first endpoint with a score of 1.02. |
| 8,762.5 | Last active sample. L 0, C 88, side 0 gives 1.46356. LCD shows 1.47. |
| 8,763 | State 9. CPU1 has selected 15 / 160 / 1. The fast score for the second endpoint is 1.87. Contacts still show the old network. |
| 8,764.5 | All three virtual EEPROM writes are visible. |
| 8,766.5 | Capacitor disconnected during the return. SWR briefly reaches 1.917. |
| 8,768.5 | Contacts reach 15 / 160 / 1 and SWR returns to 1.01960. |
| 8,811 | Fast SWR catches up at 1.02. |

For `08_06_26_A_V3.pk2`, CPU1 saves the first endpoint at offsets +0xD894–0xD8CC from 0x9D000000. The comparison at +0xD920–0xD94C uses an unsigned strict less-than at +0xD928. It returns to the first endpoint if its fast score is lower. A tie keeps the second. This compares the **two search endpoints**. It does not guarantee the minimum instantaneous physical SWR encountered along the way.

CPU1 RAM offsets are +0x316 for the fast 32-pair result, +0x344 for the averaged meter, +0x3D8 for the first score, +0x3DA / +0x3DC / +0x3DE for its side / C / L, and +0x7B2 / +0x7B6 / +0x7B8 for working L / C / side. These addresses refer to this build only. In the web fixture, the virtual record at 0x104A8–0x104AA holds L, low C and the upper C bits with side in bit 6. The saved bytes were `0F A0 40`.

In [34 web trials](../efhw-response/results.csv), CPU1 restored the first endpoint 29 times. The old sample differed from the settled SWR 28 times. A side change can leave SWR unchanged. The test now reads back the virtual EEPROM after releasing PTT and checks against the settled contacts. The largest settled penalty relative to the best network held for at least 20 ms with RF was 0.01674. The [separate CAT traces](ci-v) start when both tune and PTT have been applied and use a different initialization sequence.

### Did any stock builds really stop near 1.46?

Yes. I replayed [all 38 stock builds](held.csv) at 5 W with normal foldback and seed 1. All 38 matched the previous exit state, time, final SWR, network, write count and transition counts. Of those, 28 finished at 1.0196. Three finished at 1.4636 — 1.3K-FA `30_09_20_D.pk2` and `02_12_20_C.pk2`, and 1.5K-FA `02_12_20_C.pk3`. The lowest observed SWR in each was 1.458089 at 0 / 80 / 1, held for 47 ms. They settled at 0 / 88 / 1. They never visited the near-perfect match in this replay.

The largest gap across all 38 was about 0.022 on the 2011 2K-FA, from 1.4741 to 1.4960. These searches show no large discarded improvement at this frequency. A different load or detector response could produce a different outcome. Only the June web tests above decode the EEPROM bytes. The all-build replay checks contact outcomes and counts writes.

## Testing a 40 m change in AUTO

I changed the [development CPU1 search](../../c-lab/scalar.c) for pulsed operation at 7,000–7,300 kHz. For a near match with measured reflection code above 135 and at most 476, it tries L offsets of ±1, ±2 and ±3 and then the same C offsets around the best measured L. It stops early at 90 or below, requires an improvement of more than 40 counts to replace the candidate and reserves two of 40 readings for verification and fallback. Other bands retain the previous trim. The trial is bundled as v0.26.0. Firmware manager retains v0.25.0 for the baseline.

| Comparison | Median SWR, old → trial | Median ms | Median changes |
|---|---:|---:|---:|
| 25 measured points plus 7.025 and 7.140 MHz, three seeds, June V3 | 1.0416 → 1.0159 | 546.5 → 647.5 | 8 → 10 |
| 7.025 MHz, 37 profiles, seed 1 | 1.0592 → 1.0139 | 840.5 → 640.5 | 14 → 10 |
| 7.140 MHz, 37 profiles, seed 1 | 1.0782 → 1.0288 | 840.5 → 1,748.5 | 14 → 32 |

All 81 paired trials completed. SWR improved in 65 and tied in 16 at reported precision. All 74 profile comparisons improved against the previous seed 1 runs. These sets overlap. The February 2019 1.5K-FA has stock support only. The extra search makes most sense when a closer match matters more than settling time or relay activity.

## Radio and probe sensitivity

The [individual trials](experiments.csv) use the June 2026 1.3K-FA. Each stock curve used nine frequencies and seed 1. The simulated radio limits reflected power with a first-order response. The time constants are illustrative.

| Radio | SWR knee | Attack / recovery (ms) | Completed | ≤ 1.50 | 7.025 MHz |
|---|---:|---:|---:|---:|---:|
| Fixed 5 W | — | — | 6 | 5 | 1.0196 |
| Early | 1.67 | 2 / 50 | 4 | 4 | 1.4520 |
| Normal | 2.00 | 2 / 50 | 6 | 6 | 1.0196 |
| Slow | 2.00 | 15 / 250 | 6 | 6 | 1.0196 |
| Late | 3.00 | 2 / 50 | 6 | 5 | 1.0196 |

At 18.100 and 50.100 MHz the early curve ended in stock state 13, the weak-carrier retry path. Minimum simulated drive reached 1.07 and 0.95 W respectively. The radio can alter both the search route and the chance of completing it.

AUTO uses an internal probe. An offline source started at 4.6 W and chose 4.6 or 5 W for the next pulse according to whether the previous reflected/forward amplitude ratio reached 0.45. The fixed 5 W source completed 15/24, adaptive 14/24. Neither rescued 1.850, 3.600 or 5.357 MHz. Adaptive lost one 50.100 MHz run. All failed AUTO trials had zero EEPROM writes. **Keep the fixed source and existing protection limits.**

At 50.100 MHz, seed 1, the [first sample of pulse 15](probe.csv) had raw AN0–AN3 values 46 / 13 / 50 / 22. CPU1 scales these to 99 / 17 / 108 / 47. The [supervisor](../../c-lab/supervisor.h) requires both active forward channels to reach 100 to use the probe limits. AN0 missed by one count, so the ordinary bridge rule applied. Three times 47 exceeds 108. This explains fault 1032 even though the antenna code was only 272 and the settled network SWR was 1.3656. The simulation ended before any write. This is a distinct issue from the 350 cutoff.

The separate [static ADC check](quantization.csv) explains why less drive need not help. With a steady profile 7 series 2 antenna bridge and no noise, 86 of 122 loads at or above 3.5 SWR quantized below the 350 gate at 5 W. At 4.6 W none did, but 11 lower loads now reached the gate. At 29.143 MHz the normalized codes move from 112/58 to 108/56, shifting the computed score from 348 to 350. This isolates rounding on one input path. It does not predict the combined supervisor decision.

## All measured in-band samples

The June V3 pair ran each of 660 in-band samples from the [5,001-point sweep](../../web/sweeps/EFHW.s1p). This is a dense comparison on one hardware profile. The [earlier 13-frequency study](../efhw-dynamic/README.md) covers all builds. Each sample uses the original complex load and nearest integer kHz for firmware and network calculations. The windows include 5.3515–5.3665 MHz and 50–54 MHz. The sweep weights bands by bandwidth, so 339 samples are on 6 m.

The [paired results](bands.csv) use seed 1, the detector dynamics, 5 ms operate and 3 ms release assumptions of the earlier study, a 5 W normal-foldback radio for stock and the unmodified bundled AUTO internal 5 W source. Each completed network was independently recomputed from its settled L/C/side. Success means completion and SWR ≤ 1.50. State 9 is a stock completion, 12 an early exit and 13 the weak-carrier retry path. AUTO can save or report an existing match.

| Result | Stock | AUTO v0.25.0 |
|---|---:|---:|
| Completed | 524/660 | 619/660 |
| SWR ≤ 1.50 on HF | 176/321 | 285/321 |
| SWR ≤ 1.50 on 6 m | 303/339 | 333/339 |
| SWR ≤ 1.50 overall | 479/660 | 618/660 |
| Median SWR, 519 common completions | 1.1084 | 1.0862 |
| Median simulated time | 7.713 s | 2.1515 s |
| Median network changes | 122 | 40 |

Stock had 119 early exits and 17 weak-carrier retry exits. AUTO had 36 bridge trips and five INVALID exits near 52.65 and 53.06 MHz, all without writes. Stock completed all 339 searches on 6 m. AUTO also saved a borderline 1.5015 result at 53.038 MHz, which misses the reporting criterion.

**Interpret the gap cautiously.** Of 122 loads at or above a bare SWR of 3.50, AUTO accepted 86 under the modeled 5 W ADC scaling, including 84 on 10 m. That accounts for much of the HF difference. The model does not establish safe operating limits or a comparable advantage on real hardware. The 14.004 MHz AUTO completion reused a match with no writes.

For the 25 measured 40 m loads, stock reached a median 1.0213 versus 1.0567 for v0.25.0. The new trial reached 1.0155, lower than stock on 18 loads, tied on four and higher on three. Median simulated time was 840.5 ms for the trial versus 5,455 ms for stock. The trial is shown separately in the explorer.

## Reproduce offline

Use the [benchmark setup](../../c-lab/EFHW.md#reproduce), a fresh OUT directory, and the licensed images available to you. Set PYTHONPATH to include simulator, experiments, c-lab and the repository root. Run from c-lab. The February 2019 package is only needed for the 38-stock replay. Reduce worker counts as needed. The point runner resumes whole rows, so use a new output folder when changing settings.

~~~text
python -c "from build import build;build(watch=True,autonomous=True);build(watch=True,autonomous=True,graphics=True)"
python ../experiments/efhw_response.py OUT/web 2
python efhw_endpoint.py OUT/ci-v
python efhw_held.py PATH/13_02_19_B.pk3 OUT/held.csv 4
python efhw_spot.py OUT 2
python efhw_variants.py OUT/tests 5
python efhw_probe_trace.py OUT/probe.csv
python efhw_points.py OUT/points 11 stock auto
python efhw_search_report.py OUT OUT
python efhw_explorer.py OUT
~~~

The web result and restore trace are in OUT/web. In [bands.csv](bands.csv), a is stock and b is v0.25.0 AUTO. In [controls.csv](controls.csv), a is the release or fixed probe and b is the trim trial or adaptive probe. All medians and lower-SWR counts use common completions. Success counts use every attempted point. Network changes count commands, so the final return after stock search exit is outside that count. Timing includes different start and save procedures. These are simulated user workflows, not processor benchmarks.
