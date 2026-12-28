# Does stock firmware wait for RF to cease?

[Rapid PTT re-keying, CPU2 countdown and transfer commands across 37 builds](PTT-REKEY.md)

[Hardware reference](README.md) · [Contact exposure](CONTACT-EXPOSURE.md) · [Detector conversion and protection](RF-CHAIN.md) · [Events](rf-study/gate.csv) · [Executed load sites](rf-study/gate-loads.csv)

**None of the 37 stock pairs required a zero RF indication before the tested filter commands or PTT release.** All 36 with distinct adjacent L/C memories also changed tuning with sustained RF readings. There was no evidence that an idle PA current or discharged rail was required. This applies to the tested paths. It cannot exclude a conditional wait with a timeout, another protection path or an independent electrical interlock.

This was an offline fault-injection study. The inputs deliberately stay high even when the outputs request inhibition. They are independent of the modeled signal path. The experiment cannot establish whether RF reached a moving contact or whether a real amplifier hot-switches. Do not repeat the keyed tests on equipment.

## What changed with the counter running

The paired applications started on 7.140 MHz, CAT off, synthetic antenna 1 memories and held PTT. Each branch restored the same in-process snapshot. Elapsed times are from the imposed frequency change to the first observed L change or first filter change, including intermediate filter codes. A 100 µs observation slice cannot resolve shorter pulses or the order within a slice.

| Family | Pairs | L/C changed at 7.160 MHz | Filter changed to 20 m at 14.060 MHz | RF1 low at first L / first filter |
|---|---:|---:|---:|---:|
| 1.3K-FA | 13 | 13 | 13 | 6 / 6 |
| 1.5K-FA | 13 | 13 | 13 | 7 / 7 |
| 1.5K Taurus | 4 | 4 | 4 | 3 / 3 |
| 2K-FA | 6 | 6 | 6 | 0 / 0 |
| 1K Taurus | 1 | 0 | 1 | — / 0 |

The older non-Taurus 1K is outside the matrix. The pk5 fixture produced no adjacent L/C change, so it supplies no evidence about an L/C interlock. On the others the final L/C commands went from 4/22 to 12/90. All 37 reached the expected 20 m filter code, 2 on the 2K decoder or 0x0020 on the smaller boards. The first filter output may be an intermediate 0 or 0x00A0.

In the held branch the first L change came at 100.2–220.2 ms and first filter change at 99.5–241.5 ms. At **all 73 events** the stock scan words still contained PA forward/reverse 180/8, antenna forward/reverse 180/8, input 100 and AN8 180. CPU1 held nonzero PA power (46.1–92.6 indicated W), peak result (59.9–84.2 indicated W), 38.9–39.6 indicated V and current code 16 or 17. These are synthetic calibration results. The numerical power fields use different conversion paths. Neither measures contact power.

The same 16 flagged builds in the [earlier audit](SWITCH-AUDIT.md) had RF1 low at both first commands. Nine had KIN low and K_OUT high. Seven had both high. RF1 low requests bias. It does not show conduction. Three early pk3 builds began the first series with RF1 high (29_07_19_A, 17_04_20_A and E). After a further 500 ms all 37 began with RF1 low and the same 16 still had it low at the command.

## Matched controls

1,406 replay branches comprise 17 cases per destination and four release cases per pair. The later series adds 500 ms at 7.140 MHz before changing frequency. Compare each to its own baseline because counter and averaging phase matter.

| Intervention | First L command | First filter command |
|---|---|---|
| Remove counter input only, keep detectors high | 0/37 | 0/37 |
| Set all RF detectors to zero 500 ms beforehand, keep counter | 36/37 | 37/37 |
| Hold increased forward and AN8 at 260, voltage at 575, current at baseline offset +50 | 36/37 | 37/37 |
| Set current to idle or voltage to 220, separately, 500 ms beforehand | 36/37 each | 37/37 each |
| Drop RF detectors 30 ms after the change | 36/37 | 37/37 |

Against the settled baseline all first command times above with a command were within 0.1 ms. The high case registered 96.4–193.3 indicated W at the command. In the dark case the RAM result was zero at the trigger and first command. The 30 ms drop gave identical times, but 17 commands per destination still had a nonzero PA power result. A stale reading is possible even after the inputs drop.

In the first series, removing antenna detectors, input or AN8 independently gave identical first times. Removing PA detectors including AN8 at the frequency step advanced some commands by up to 2.1 ms. Raising PA reverse alone to 160 delayed some by up to 1.8 ms. Switching still occurred. Those small differences do not identify a specific wait instruction. The step_RF case drops the channels only after an observed RF1 rising edge. That edge preceded the command in just 27/36 and 28/37 cases respectively.

CPU2 averages AN1/AN2 and reports via SPI type 02. In the held case the ADC pair was 500/20 (500/532 on Taurus). The most recent report could already be 114 ms old. When voltage was stepped to zero at the trigger, only 27/36 and 21/37 first commands had the new voltage in CPU1 RAM. The settled controls verify the changed values reached CPU1. A supply-off request alone gives no evidence of discharge.

## What CPU1 actually read

A second execution instrumented direct GP-relative load instructions before boot. All 73 first command times matched the uninstrumented captures. The prior_5ms column covers the 50 complete slices immediately preceding the command slice. Last timestamps refer to slice starts. The trace counts execution at a load site, including branch delay slots. A load need not influence a decision. Indirect accesses, cached registers and other flags are outside this probe.

| Stock word | Windows with a load since trigger | With a load in preceding 5 ms |
|---|---:|---:|
| Raw V / I | 73 each | 13 each |
| Converted voltage | 0 | 0 |
| Converted current | 73 | 67 |
| Peak power result | 73 | 71 |
| PA power result | 16 | 16 |
| PA SWR | 73 | 55 |
| Antenna SWR | 2 | 0 |
| AN0–4 means and AN8 | 73 each | 0 each |

For 08_06_26_A_V3.pk2 CPU1, +2A54 loads the peak word at RAM 0x356 in a counter path that can read TMR4 at +2A90. The +3300 current load leads to a state-dependent check for current code at least 120 and peak below 11, with a 3000 timer constant. The +3438 PA SWR load leads to checks for at least 201 and peak at least 301, with a 5000 timer constant. These are examples of frequency acquisition and [fault supervision](RF-CHAIN.md). They do not demonstrate an RF-off acknowledgement. This build changed L at 220.2 ms with PA power 58.7 indicated W.

## Release of PTT at unchanged frequency

Each pair was allowed another 500 ms to settle. The four branches released PTT with RF and counter held, counter alone removed, both removed immediately, or both removed after 30 ms. **Every pair reproduced its own RF1, KIN and K_OUT timings in all four cases.** KIN dropped at 1.5–6 ms, K_OUT at 1.5–29.5 ms and RF1 rose at 0.6–24.5 ms. Even the latest command preceded the 30 ms tail cutoff. The stored PA power remained nonzero at every release command even in the immediate quiet control.

For the June 2026 pk2 example RA7 fell at 1 ms, RF1 rose and KIN dropped in the 5 ms slice, then K_OUT dropped and RA7 rose at 14 ms. Eight 2020–21 pk2/pk3 builds briefly cleared and restored the 40 m filter bit one sample apart. This is a sampled output excursion, not evidence of mechanical release.

## Reproduction and implications

Run from the lab root with the private library available. All timings are simulator observations. The saved-data tests run without firmware or devices.

```text
python simulator/rf_gate.py FIRMWARE_DIRECTORY gate.csv --all
python experiments/rf_gate_reads.py FIRMWARE_DIRECTORY gate-loads.csv
python -m unittest test_rf_gate
```

The event file logs start, observed state changes and endpoint. Target 7140 denotes release. AN columns are applied ADC codes, n columns are conversion counts since trigger, Vset/Iset are CPU2 codes, Vspi/Ispi are the latest transmitted pair, age_ms is report age, Vraw/Iraw are CPU1 RAM and V/I are converted words. RF0 polarity varies by board. L, C, side, filter and ant describe expander outputs. The separate load file records RAM addresses, values and application-relative instruction offsets. See [replay](../simulator/rf_gate.py), [probe](../experiments/rf_gate_reads.py) and [checks](../tests/test_rf_gate.py).

For replacement firmware, keep command timing separate from proof of RF cessation. Model stuck detectors, stale feedback, externally sustained drive and missing counter edges independently. A timeout should flag an unresolved condition in the simulator. These observations provide no validated RF-safe threshold or physical contact settling time.
