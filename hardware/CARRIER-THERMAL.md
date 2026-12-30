# Continuous carriers, cooling and thermal protection

> **Simulation limits.** The [hardware models](README.md#how-to-interpret-the-results) have not been validated on physical amplifiers. Use the estimates to test firmware behavior. They cannot establish calibration values or safe operating limits.

[Offline trace viewer](carrier-view.html) · [110-row comparison](../evidence/carrier-summary.csv) · [Power timer disassembly and thresholds](OUTPUT-LEVELS.md) · [Board signals](CONTROL.md#fans-temperature-and-power)

**Simulation only.** The original application pairs execute in Startup Lab. Drive, detector calibration, gain, current, temperature, fan motion and airflow are simulated. Never use these loads, durations or temperature steps as operating limits or a test procedure on an amplifier. AUTO is experimental and lacks demonstrated parity with stock protection.

![June 2026 stock 1.3K-FA trace with power, temperature and RPM over 90 seconds](../docs/images/carrier-view.png)

Open the HTML file locally. Choose a build, starting level and test, then move the time cursor. The power trace follows the simulated RF path. The temperature trace follows the thermal mass. The sensor and LCD can lag. The two RPM curves overlap when the pairs run at the same speed.

## What happened to the 1.3K-FA?

With stock `08_06_26_A_V3.pk2`, 7.140 MHz, ANT1, 50 + j0 Ω, 15 W simulated drive and open ALC, the LCD indicated 1.03 SWR. The timer and the thermal response made separate decisions during the same continuous transmission.

| Time after keying | Level | Forward W | Thermal mass °C | RPM A / B | Observation |
|---:|---|---:|---:|---:|---|
| 0.5 s | MAX | 1,299 | 24.2 | 873 / 0 | PA active |
| 3.3 s | MID | 900 | 30.1 | 857 / 0 | First lower power sample. STEADY OUTPUT POWER EXCEEDING LIMITS visible at 3.5 s |
| 14.0 s | MID | 900 | 45.3 | 874 / 240 | First sample with pair B moving. LCD showed 42 °C |
| 30 s | MID | 900 | 63.6 | 2,080 / 2,080 | Cooling ramps up |
| 52.1 s | LOW | 500 | 76.5 | 3,571 / 3,571 | INTERNAL OVERHEATING. LCD showed 76 °C |
| 90 s | LOW | 500 | 69.9 | 3,071 / 3,071 | Still transmitting in OPERATE |

Starting directly at MID produced LOW at 53.5 s. Starting at LOW held 500 W and ended at 66.6 °C. None of the three runs entered standby. The sustained-power routine tests **corrected mean** power against 1,050 W with a first qualifying counter value of 3,001. It does not reduce MID on this build. The second change was thermal. The observed 52.1 seconds depends on the lab model.

## Matched-load comparisons

[Normal runs](../evidence/carrier-normal.csv) · [MAX detector and selector samples](../evidence/carrier-mean.csv) · [Accelerated runs](../evidence/carrier-heat.csv)

Each starting level uses a fresh copy of the same idle board checkpoint. The normal test uses the default gain and 15 W on the 1.3K-FA or 60 W on the other models. Each run lasts 20 simulated seconds, extended to 90 s for all three starts on the June 2026 1.3K-FA. The bench samples at 100 ms, saving changes in state, level or LEDs plus 500 ms snapshots. `op` and `tx` reflect active-low front-panel indicators. A power change can precede its LCD message.

| Family | Builds | Normal starts | MAX starts with steady warning | Accelerated starts ending in standby |
|---|---:|---:|---:|---:|
| 1.3K-FA | 13 | 39 | 12 | 6 |
| 1.5K-FA | 13 | 39 | 3 | 4 |
| 1.5K-FA Taurus | 4 | 12 | 0 | 5 |
| 2K-FA | 6 | 18 | 6 | 18 |
| 1K-FA Taurus | 1 | 2 | HALF and FULL only | 1 |
| **Total** | **37** | **110** | **21** | **34** |

All 110 normal runs ended in OPERATE. Fifteen of the 36 MAX starts first reduced at 3.3–3.4 s and six at 15.3 s. The other 15 had no reduction within 20 seconds. The actual selector, 1.5 s mean sample and isolated comparisons explain all 36 outcomes in this window.

* In October 2015 1.3K firmware the simulated RF path produced 1,299 W, but the corrected mean was 1,137.4 W, below its 1,200 W threshold.
* Eight older 1.5K images used selector 25 and a 480,001-tick comparison. Two 2021 V3 images used 60,001. A 20 s run cannot establish behaviour at those deadlines.
* Three newer 1.5K Taurus images use 60,001. The May 2024 Taurus threshold of 2,050 W exceeded the simulated output. No steady reduction was found at a reachable 1K Taurus level.
* The August 2020 D 2K firmware also has a MID comparison at 1,120 W. The MID fixture did not sustain that corrected reading.

In the second set of 110 runs, 15 W and an artificial 23 dB gain applied to every family. Thermal mass and sensor evolution ran at 25× for 20 s. Motor response and firmware timers ran normally. **This changes the ordering of events.** It cannot predict elapsed times on hardware. In 34 cases EXCESS OVERHEATING accompanied loss of OPERATE. Another 34 showed INTERNAL OVERHEATING and remained in OPERATE. In 16 of the 34 standby cases both messages were sampled. No steady warning was sampled in the accelerated set. The simulated 2K LOW endpoint is 800 W and some displays clip at 600 W. All 18 accelerated 2K starts tripped. This is a fixture result, not a reliability comparison between models.

## Temperature response and fan hysteresis

[2 °C ramp and return](../evidence/carrier-ramp.csv) · [Longer holds and recovery](../evidence/carrier-hold.csv)

To separate temperature from the carrier timer, each stock pair started at its highest level with 2 W drive. The fixture held the sensor and thermal mass at the same simulated temperature. The first sweep ran 24→116→24 °C in 2 °C steps of 300 ms. The table reports the **first sampled response**, including firmware latency. A blank in the CSV means no transition in that window.

| Group | First reduction | First loss of OPERATE | Builds |
|---|---:|---:|---:|
| May 2011 2K | 74 °C | 96 °C | 1 |
| Most recent group and several earlier images | 76 °C | 98 °C | 21 |
| November 2021 1.3K B/C and September/October 2021 1.5K V3 | 88 °C | 110 °C | 4 |
| Three older 1.3K and eight older 1.5K images | 106 °C | None through 116 °C | 11 |

The second sweep held each point for 1.2 s. It moved through 34–46 °C in both directions while still in OPERATE, then 76, 88, 106, 116, 120, 125, 130, 135 and 30 °C. First standby samples occurred at 106 °C (22), 116 °C (4), 120 °C (7) and 125 °C (4). All 37 virtual boards remained powered and in standby after the final 1.2 s at 30 °C with PTT still requested. No hard power-off or automatic re-entry to OPERATE was observed. Dwell time and sampling matter. A power level can change twice between observations.

All four smaller June 2026 images showed the same pair B behaviour. On warming through 41 °C the modeled demand stayed near 1%, below the rotor start threshold. At 42 °C it reached 12.2%. On cooling it held 12.2% through 39 °C and returned to 1% at 38 °C. On the June 2026 2K both pairs share a command. Demand rose from zero to 100% at the 40 °C sample, settled to 45% by 42 °C, stayed at 45% down to 38 °C and reached zero by 34 °C. These are observations of path dependence at the stated dwell time. Fan inertia, firmware scheduling and explicit hysteresis can all contribute.

The ramp CSV includes raw OC1/OC2 compare registers and inferred demand in percent. Some builds supply RAM commands, others use PWM ratios. The model stops below 6% demand and otherwise targets 500 + 3,500 × demand fraction RPM, with a 350 ms time constant. Its 500 J/K thermal node uses 2–12 W/K conductance and a lagging sensor. The separate filter and supply fans are outside that cooling term. See [stock fan model](../simulator/feedback.py) and [thermal model](../simulator/plant.py).

## Interrupted carriers

[Isolated timer cases](../evidence/carrier-gaps.csv) · [Dual-processor burst tests](../evidence/carrier-bursts.csv)

The isolated test covered 168 qualifying level and selector combinations on 36 builds. For every combination the control reduced at the original deadline. A single sampled dip of 0.1 W below threshold, zero mean, loss of TX, or both zero and loss of TX prevented that change. All four cases reduced at the new deadline after qualifying again. Calls unrelated to the timer were stubbed. The 1K Taurus had no qualifying reachable level.

With both processors executing the June 2026 1.3K image, the test interrupted the signal 2 s after keying. RF-only interruptions and simultaneous RF/PTT interruptions gave identical first reduction samples to 10 ms resolution.

| Gap | Time from reapplication to MID | Total time to MID |
|---:|---:|---:|
| None | 1.30 s from test marker | 3.30 s |
| 1 ms | 1.30 s | 3.301 s |
| 20 ms | 3.20 s | 5.22 s |
| 100 ms | 3.25 s | 5.35 s |
| 500 ms | 3.23 s | 5.73 s |

Twelve 2 s bursts separated by 500 ms of release ended each burst at MAX. This test does not exclude an independent repetitive-duty alarm under other conditions. Sampling phase and detector persistence matter. Neither the observed gaps nor the power timer provide a safe duty-cycle specification.

## Replacement AUTO comparison

[High drive](../evidence/carrier-auto.csv) · [Fault onset](../evidence/carrier-onset.csv) · [Low drive control](../evidence/carrier-light.csv)

AUTO v0.21.3 runs the replacement pair against 37 hardware profiles. The high-drive comparison starts at the highest level and uses the same inputs as the normal stock test, with sequenced keying. The first five seconds are free-running. Temperature steps follow.

* All 13 1.3K profiles held MAX through five seconds. The stock three-second policy is missing from this AUTO behaviour. Fan control cannot substitute for sustained-power supervision.
* The other 24 profiles reached fault mode before the high-drive thermal steps. A separate 10 ms onset trace found CPU1 fault bit 2 (POWER) and no CPU2 fault at first detection. This flag covers multiple checks. It does not identify an individual sensor. Forward power can still show bypass drive. Do not interpret these cases as thermal trips.
* At 2 W all 37 AUTO profiles remained in TX at the 72 °C sample and entered fault mode at 73 °C. They remained in fault mode after release and 1.5 s at 23 °C. The [CPU2 supervisor](../c-lab/peer_board.h) uses AN0 count 225 for heat protection. Its 25/45/70/100% fan requests step at counts 100, 135 and 180, using the hotter demand, with full cooling on a fault. The [CPU1 supervisor](../c-lab/supervisor.h) also has profile-specific limits.
* In AUTO CSVs, mode 3 is TX and 6 is fault. The `fault` column is the RF trip latch at slot 115. Use the CPU1/CPU2 columns of the onset file for full fault masks. AUTO level values follow the firmware indexing. A nonzero `op` is an operate request.

Retain the existing inhibit and fault latches. Before claiming stock compatibility, qualify a separate mean-power timer, staged thermal reductions and recovery behaviour. Investigate the POWER path under high drive before comparing thermal timing outside the 1.3K family.

## Reproduce offline

Use the normal Startup Lab dependencies, the same bundled AUTO pair and all 37 matching packages under `firmware/`. Run from the repository root. The scripts replace the corresponding evidence files. Set `SPE_WORKERS` to limit concurrent processes. The isolated timer script also needs the simulator modules on the Python import path.

```sh
python tests/web_carrier.py normal
python tests/web_carrier.py heat
python tests/web_heat_ramp.py ramp
python tests/web_heat_ramp.py hold
python tests/web_mean.py mean
python experiments/multiplier_limits.py firmware evidence/carrier-gaps.csv --gaps
python tests/web_bursts.py
python tests/web_auto_thermal.py auto
python tests/web_auto_thermal.py light
python tests/web_auto_thermal.py onset
python tests/carrier_report.py
```

See [experimental AUTO carrier limits, POWER trips and cooling controls](AUTO-THERMAL.md).
