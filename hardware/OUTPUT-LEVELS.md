# Stock output protection by power level

[Hardware index](README.md) · [Output comparison and timer CSV](../evidence/output-levels.csv) · [Calibration and detector paths](POWER-CALIBRATION.md) · [Input drive protection](INPUT-OVERDRIVE.md)

## What causes a power reduction?

The sustained-carrier routine reads CPU1's corrected mean PA power in deciwatts. It can lower the power setting without entering standby. The digital drive comparator, excessive current, temperature, mismatch and other faults have separate paths. An empty threshold in the CSV says only that this routine did not reduce that particular level.

| Firmware group in the library | Builds | MAX to MID | First elapsed counter value | MID to LOW |
|---|---:|---:|---:|---|
| Standard 1.3K and 1.5K V3 from September 2022 | 9 | 1,050 W | 3,001 | None observed |
| Earlier 1.3K and 1.5K except October 2015 | 16 | 1,100 W | 15,001, 60,001 or 480,001 | None observed |
| 1.3K October 2015 | 1 | 1,200 W | 15,001 | None observed |
| 2K May 2011, March 2016, October 2017, August 2020 A | 4 | 1,200 W | 3,001 | None observed |
| 2K August 2020 D | 1 | 1,120 W | 3,001 | **1,120 W at 3,001** |
| 2K June 2026 | 1 | 1,200 W, or 1,600 W for internal selector 3 | 3,001 | None observed |
| 1.5K Taurus May 2024 | 1 | 2,050 W | 90,001 | None observed |
| 1.5K Taurus March and April 2025, June 2026 | 3 | 1,050 W | 60,001 | None observed |
| 1K Taurus June 2026 | 1 | HALF and FULL only | No reduction in either state | Inapplicable |

No LOW to standby operation was demonstrated here. For the August D image, the function starts at +0xE1C8. At +0xE244 it subtracts one from the level and accepts unsigned results below two. Both levels 1 and 2 enter the power check. The two comparisons at +0xE258 and +0xE288 use 0x2BC0 (11,200 deciwatts). The timer test adds 0xBB8 (3,000) at +0xE2C4. Stores at +0xE310 and +0xE318 select the next lower level. These are independent starts at each level. The test does not assume one long transmission automatically produces two consecutive changes.

The old 1K Taurus result of 1,050 W at 60,001 ticks came from injecting level 2. The actual panel has HALF = 0 and FULL = 1. The old synthetic result is retained in the historical calibration CSV for reproducibility.

### Scope and verification

The [replay](../experiments/multiplier_limits.py) locates the original MIPS routine and executes it twice with a controlled guest clock, TX and OPERATE set. It substitutes unrelated callees, including external effects. The 494 cases cover 110 different package/level combinations with additional internal selector probes where present. These selector values exercise branches and are not assignments of hardware series. The test checks one deciwatt below each boundary, equality, one tick before expiry, the first reducing tick, and an independent peak word of 0 or 65535. For unchanged levels it checks multiple inputs up to the full unsigned word and an elapsed value of 999,999. An internal 2,050 W comparison is not proof that the detector can reach it. None of these numbers is a safe drive or operating recommendation.

## Can the regional pad be identified?

[Regional survey](../evidence/regional-evidence.csv) joins the previous 40 m keyed P0 traces with the CPU1 and CPU2 PORT read inventory and a search for explicit regional labels in both application images. The only matching ASCII text was CE/FCC compliance text on the six 2K images. A compliance statement does not identify an installed pad. Among 117 admitted build/identity pairs, only two packages changed their LOW P0 command with the identity in the synthetic fixture, July 2019 pk3 (28 versus 31) and April 2020 A pk3 (50 versus 48). No 1.3K build showed such a difference. This check uses fallback calibration and previously identified direct PORT sites. It does not rule out indirect tests, population changes or factory trims.

No labelled pair of real FCC and standard boards was available to tie a bit to the physical pad. Leave PA VERSION manual. Existing read-only records from two known regional variants with matching board revision would help isolate factory differences. Do not infer a region from an isolated P0 value.

## Web detector and current model

[Matched-load results](../evidence/web-high-power.csv) cover all 110 reachable levels. The virtual input was 60 W on 40 m for 500 ms followed by a sample 100 ms after release. This short test measures response, not the sustained timers above. The stock path uses the reference 40 m inverse detector for both bridges and the established antenna reverse correction. AUTO uses square root of 512 times watts for normal reception of detector samples, matching its C conversion. Its separate ATU pulse fixture keeps its own scale. AN8 follows peak voltage with a 220 ms decay. The current estimate uses 55% illustrative efficiency and the simulated rail. CPU2 uses the board's current sensor convention, including a centered Taurus reading. The optional PA supply fixture retains its own current calculation.

All 110 had nonzero output and current, then zero direct forward reading and a decaying peak. Five 1.5K Taurus current readings clipped at 1023, MID and MAX on May 2024 and MAX on the other three. The web warning distinguishes current clipping from RF channel clipping. The modeled current is an estimate, particularly on a fixed supply. The simulation lacks per-device coupler curves and measured PA efficiency.

## AUTO drive events

Open Hardware monitor → AUTO protection history. The firmware retains the latest 16 events in volatile RAM. The interrupt withdraws permission immediately. Foreground processing marks completed drive reports shorter than 100 ms transient, reports lasting at least 100 ms persistent and onsets within one second of the previous drive onset repeated. These are replacement policy choices. A brief idle indication can clear without a latch. A persistent or repeated indication also latches in idle. During transmission or tuning the existing immediate trip takes priority over classification. No automatic return to transmit occurs. Release PTT and RF, clear injected faults and restart the simulation in standby. A restart clears the volatile log. No new EEPROM writes are required.

The [37-profile regression](../tests/web_auto_overdrive.py) checks standby bypass, active drive shutdown, retained fault after release, manual restart, two 10 ms idle events and a 130 ms event. The second short event trips before the long event. The latter checks classification with an existing latch.

## UART experiment

[Paired runs](../evidence/web-uart-compare.csv) used two seconds of timed ATU, CAT and telemetry traffic per profile following warmup. CPU1 retains its fixed 125 µs service grid because coalescing it delayed a frame in early tests. The opt-in CPU2 scheduler predicts the next receive byte on that same grid. It shortens the step during pending transmit interrupts, queued receive processing, or recent serial activity. The detailed peripheral and independent-clock modes retain the original scheduler.

All 37 profiles produced identical telemetry bytes across 4,810 paired frames, with no recorded CAT misses. The median of five-worker measurements was 0.7402× fixed and 0.7770× experimental, with 6,630 fewer scheduled slices per profile. The comparison covers observable counters and telemetry, not all internal states or interrupt interleavings. A [single-worker follow-up](../evidence/web-uart-faults.csv) ran six seconds on the June 2026 pk2 profile at 0.7813× fixed and 0.8066× experimental. The drive, SWR and simultaneous fault replays had matching streams, 0.5 ms latch time, 1 ms to modeled probe silence and 20 ms to the fault frame. Fixed scheduling remains the default.

## Reproduce offline

From c-lab with the normal native environment and local firmware library, run

```sh
python ../experiments/multiplier_limits.py ../firmware ../evidence/output-levels.csv --levels
python region_survey.py
python -m unittest test_irq test_serial
```

From the repository root with rebuilt AUTO images, run

```sh
python tests/web_high_power.py
python tests/web_auto_overdrive.py
python tests/web_uart_compare.py
python tests/web_uart_faults.py
python -m unittest discover -s tests -p test_multiplier.py
```
