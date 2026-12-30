# Stock output protection by power level

> **Simulation limits.** The [hardware models](README.md#how-to-interpret-the-results) have not been validated on physical amplifiers. Use the estimates to test firmware behavior. They cannot establish calibration values or safe operating limits.

[Hardware index](README.md) · [Output comparison and timer CSV](../evidence/output-levels.csv) · [Calibration and detector paths](POWER-CALIBRATION.md) · [Input drive protection](INPUT-OVERDRIVE.md)

See [the carrier and thermal study](CARRIER-THERMAL.md) for timed MAX, MID and LOW runs, fan response, interruptions and AUTO differences.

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

Open Hardware monitor → AUTO protection history. The firmware retains the latest 16 events in volatile RAM. The interrupt withdraws permission immediately. Foreground processing marks completed drive reports shorter than 100 ms transient, reports lasting at least 100 ms persistent and onsets within one second of the previous drive onset repeated. These are replacement policy choices. A brief idle indication can clear without a latch. A persistent or repeated indication also latches in idle. During transmission or tuning the existing immediate trip takes priority over classification. No automatic return to transmit occurs. Release PTT and RF, then clear any injected faults. In AUTO v0.21.3 an isolated keyed drive or analog SWR trip clears automatically after detector decay and 50 simulated ms of quiet. The tone repeats at 500 ms intervals while the signal persists. An idle-only drive latch still requires DISP after quiet. A normal analog SWR trip requires a forward sample of at least 26 counts and reverse above one third of forward on either bridge. This corresponds to above 2.00 in the idealized detector model. The ATU probe and digital protection paths remain separate. See [stock firmware thresholds](../docs/PROTECTION.md). This returns to standby with the log intact. Other latched faults still require resolving the cause and restarting. A restart clears the volatile log. No new EEPROM writes are required.

### AUTO timing and measurement checks

[The AUTO browser regression](../tests/web_swr_ack.py) ran the same replacement CPU pair on 37 simulated board profiles. It changed from 7.140 to 14.200 MHz with 5 W into 50 Ω, checked the DISP page, repeated at 85 Ω and returned to 7.140 MHz into 30 + j30 Ω. All 37 showed amplification on the matched load and returned to standby automatically after releasing the mismatch.

On the June 2026 1.3K-FA profile at LOW, 50, 85, 90, 95, 99 and 100 Ω yielded 1.00, 1.70, 1.79, 1.90, 1.97 and 1.99 on the antenna bridge with 498 W displayed. At 101 Ω the PA was inhibited. Once the output fell to 5 W the quantized bridge reading was 2.00. The displayed post-trip reading can differ from the sample that triggered the comparison. SWR at the PA and antenna can also differ when the ATU is active.

Early drive on a band change can still trigger a separate RF switching timeout with a perfect match. The browser normally waits for the new frequency and routing, then asserts PTT and waits for PA release in OPERATE. This uses the simulator's independent frequency input. A physical RF-only frequency counter would need a signal to measure. Disabling this sequencing permits immediate-drive experiments.

CPU2 sends raw current counts. CPU1 now subtracts the 512-count zero point on Taurus profiles for display and uses the sensor slope when comparing against the conventional 600-count limit. Saturated centered readings remain a fault. See [sensor conversions](RF-CHAIN.md). The numerical drive readout now uses AN4 directly, since the RF activity flag combines multiple channels.

The [37-profile regression](../tests/web_auto_overdrive.py) checks standby bypass, active drive shutdown, retained fault after release, early DISPLAY rejection and automatic return to standby, preserved history, manual restart, two 10 ms idle events and a 130 ms event. The second short event trips before the long event. The latter checks classification with an existing latch.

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
