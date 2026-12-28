# What happens if PTT returns during release?

[Hardware reference](README.md) · [RF detector study](RF-GATE.md) · [Exciter inhibit](TX-INHIBIT.md) · [Contact exposure](CONTACT-EXPOSURE.md)

**A brief PTT dropout can start a transfer sequence long after PTT has returned.** In all 37 paired applications the first decision depended on CPU2 sampling the input. Once CPU2 reported release it delayed reporting a new assertion. CPU1 could cycle KIN while leaving K_OUT asserted. The time between the two messages is not a relay settling specification.

## CPU2 sampling and SPI

The [phase trials](rf-study/rephase.csv) move the start of a PTT1 interruption in 100 µs steps across one simulated millisecond of steady TX. Each row below uses ten offsets per build. [Independent SPI captures](rf-study/respi.csv) show the first 3 ms. On every trial with a release report, KIN also changed in the longer capture. No other trial changed KIN.

| PTT1 off | Offsets where CPU2 sent release, µs | Detections across 37 packages |
|---|---|---:|
| 100 µs | 400, 900 | 74 / 370 |
| 250 µs | 300, 400, 800, 900 | 148 / 370 |
| 500 µs | all | 370 / 370 |
| 1 ms | all | 370 / 370 |

This is consistent with 500 µs sampling in this steady state. These discrete phases are not probabilities. When a boundary coincides with reassertion the simulated slice finishes before the input is reapplied. Different scheduler phase or electrical input filtering could change the result.

The [CPU2 RAM capture](rf-study/recount.csv) identifies a six-state dispatcher. For June 2026 V3 pk2, +25FC checks RF12, +2718 queues the release word, +2724 loads 10 and +2740…+2758 decrements the byte until it wraps to 255. The capture locates the corresponding state and timer on each build. All 37 gave this sequence with a 500 µs gap.

| Time from release | CPU2 state | Timer | SPI tag 16 |
|---:|---:|---:|---|
| 0 | 2 | 255 | Already keyed before the test |
| 0.5 ms | 5 | 10 | Release, payload 0. The fixture reapplies PTT immediately after this slice. |
| 5.5 ms | 5 | 0 | No new report yet |
| 6 ms | 0 | 255 | Countdown wrapped |
| 6.5 ms | 1 | 10 | Input 1, payload 1 |
| 12.5 ms | 2 | 255 | Back in input 1 monitoring |

Thus the 6 ms message separation includes eleven decrements and the next scan. With longer 15 and 30 ms gaps, the assertion reports came at 15.5 and 30.5 ms. The [matched link trials](rf-study/relink.csv) repeated all three gaps with detector and counter inputs held and with both removed from release onward. The RF1, KIN, K_OUT, filter, RA7 and inhibit edges matched in all 111 comparisons. The quiet control stayed dark after PTT returned.

## CPU1 transfer commands

The [gap sweep](rf-study/rekey.csv) includes continuous PTT (gap 0), permanent release (−1) and eleven interruptions. With the initial phase fixed, 250 µs caused no observed output change. Every tested gap from 500 µs to 50 ms cycled KIN and RF1. K_OUT varied.

| Gap | Builds cycling K_OUT | Builds retaining K_OUT |
|---|---:|---:|
| 0.5, 1, 2, 4, 6 or 10 ms | 11 | 26 |
| 15 or 25 ms | 34 | 3 |
| 30 or 50 ms | 37 | 0 |

The eleven comprise all six 2K builds, October 2015 and July 2018 pk2, July 2019 pk3 and both April 2020 pk3 revisions. The last three retaining K_OUT through 25 ms were April, May and July 2021 pk3. These are sampled gaps, not exact transition thresholds.

At a 500 µs gap the six 2K builds withdrew the bias request before KIN dropped. Nineteen smaller builds did both in the same 10 µs slice. Twelve dropped KIN first, with RF1 following up to 20 ms later. Across the matrix, RF1 requested bias again 1–5.99 ms after the last transfer command returned. In 27 cases the CPU2 inhibit field returned from 3 to 1 another 510 µs later, and in six it returned 5.51 ms later. The September and December 2020 pk2 and pk3 builds held 3 throughout. The physical meaning on smaller boards is provisional.

| June 2026 application | KIN off → on | K_OUT off → on | RF1 high → low | Inhibit returns to 1 |
|---|---|---|---|---:|
| 2K | 1.5 → 6.51 | 1.5 → 6.51 | 0.51 → 12.5 | 13.01 |
| Standard 1.3K and 1.5K | 5 → 14.5 | held | 5 → 16.5 | 17.01 |
| 1.5K Taurus | 5 → 14 | held | 5 → 16 | 16.51 |
| 1K Taurus | 5 → 14.5 | held | 5 → 16.5 | 17.01 |

All times above are milliseconds after the initial release. Eight 2020–21 builds twice cleared and restored the 40 m filter command during the 500 µs gap test. Each excursion lasted 50–60 µs at this sampling resolution. Permanent release produced one excursion on each. No RF0, L, C, placement, antenna or ALC selector changes appeared in the gap sweep.

## Limits and reproduction

The paired firmware ran offline on input 1 at 7.140 MHz in the [RF gate fixture](../simulator/rf_gate.py), with 500 ms extra settling and 10 µs observation slices. PTT2 and simultaneous input changes were not exercised. The original non-Taurus 1K uses different hardware. A command pulse cannot prove a contact moved, that an exciter obeyed inhibit, or that RF was present at a contact. No safe hardware delay can be inferred from this sequence.

For replacement firmware simulations, keep the raw input, peer report, inhibit output and contact feedback separate. A return of PTT during release must not be treated as proof that the old route is still settled.

Run from the project root. Only the replays require private firmware.

```text
python simulator/rekey.py FIRMWARE_DIRECTORY rekey.csv
python simulator/rekey.py FIRMWARE_DIRECTORY rephase.csv --mode phase
python simulator/rekey.py FIRMWARE_DIRECTORY respi.csv --mode spi
python simulator/rekey.py FIRMWARE_DIRECTORY relink.csv --mode link
python experiments/ptt_counter.py FIRMWARE_DIRECTORY recount.csv
python -m unittest test_rekey
```

In the CSV files gap, offset and us are microseconds. The SPI reports column uses time=payload. RF1 low requests bias. The link trace records tag 16 even when no output changes. The 40 ms phase run checks detection only. Use the 120 ms gap sweep for recovery.
