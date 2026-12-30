# CPU1 input sensing and common failures

[IC1 activity, Timer4 timing and CPU1 diagnostic telemetry](IC1-ACTIVITY.md)

[Hardware index](README.md) · [37-build replay](bounds-study/counter-source.csv) · [Analog sweep](bounds-study/diode.csv) · [Observer results](bounds-study/input-history.csv)

**On the 2011 2K-FA drawing the counter and input meter share their pickup.** The branches can disagree after the split. A common loss can silence both. All 37 stock pairs could use counter pulses with AN4 at zero in the tested keyed transition. Firmware cannot identify the physical point where the signals split on other boards.

[AN4 versus RA14 across 37 builds and the web RF model](INPUT-OVERDRIVE.md)

[Shared pickup loss, comparator limits and AUTO mismatch warning](transfer-guard/input/README.md)

## Signal map

The reference is the [2K-FA schematic exhibit](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf), PDF pages 31, 14, 17, 15 and 18. The RF path through K3 is distinct from the sampled signal. The CPU1 board uses two subsystems on the same FREQ_PW_IN net.

```mermaid
flowchart LR
  IN["IN1 or IN2"] --> K2["K2B common 4"] --> TR["TR1 primary"] --> K3["K3B transfer"]
  TR -. coupling .-> S["TR1 secondary and R1"]
  S --> J["JP5 pin 6 and cable"]
  J --> N["FREQ_PW_IN"]
  N --> A["Limiter and U16 NE592"] --> C["U17 74HC4040"]
  G["RD0 pin 72"] -->|reset| C
  C --> F["FREQ"] --> T["RC3 T4CK pin 8"]
  F --> I["RD8 IC1 pin 68"]
  N --> D["TP5 and D11 envelope"]
  D --> P["Peak hold and TP6"] --> B["RB4 AN4 pin 21"]
  D --> M["U28 drive limit"] --> H["Bias inhibit"]
  M --> RA["RA14 INT3 pin 66"]
  D --> L["U22A/B ALC"]
  SW["Downstream PD1 and PR1"] --> Q["U27 SWR limit"]
  Q --> H
  Q --> R["RA15 INT4 pin 67"]
```

### Shared pickup

K2B selects the main exciter. K1B routes the other input to the auxiliary SO2R path. TR1 secondary pins 4 and 3 have R1 (47 Ω, 2 W) across them. JP5 pin 6 carries the sample to CPU1 with ground on pin 5. This point precedes K3. Bypass or bias withdrawal does not necessarily remove the measurement. A fault in selection, the transformer, termination, harness, return or common node can affect both branches. A shunt fault on one branch can load the other.

### Counter branch, page 17

1. R46 and R47 (100 Ω each) present 50 Ω in parallel. R44 (510 Ω) and C22 (100 nF) feed R48 (1.5 kΩ), antiparallel D17/D18 (1N34A) and U16 pin 1. Pin 14 is referenced to ground. The two terminations and nonlinear clamps make the transformer ratio alone insufficient to determine sensitivity.
2. U16 is an [NE592 differential video amplifier](https://www.onsemi.com/download/data-sheet/pdf/ne592-d.pdf). The drawing shows open gain-select pins, with R43/R50 (196 Ω), D16/D19 (7.5 V) and C21/C25 (100 nF) conditioning the ±12 V rails. Output 7 feeds C23 (100 nF). Output 8 is unused.
3. R45 (2.49 kΩ to +5 V) and R49 (2.21 kΩ to ground) give a nominal 2.35 V bias. The assembly drawing marks U37D unpopulated and R83 zero ohms across it. A logic threshold, hysteresis or minimum RF power cannot be inferred from the bias alone.
4. U17 clocks on pin 10. RD0 high resets pin 11 and low permits counting. The [4040 pinout](https://assets.nexperia.com/documents/data-sheet/74HC_HCT4040.pdf#page=4) and drawn pin 7 indicate ÷4. RC3/T4CK and RD8/IC1 see the same FREQ output. Neither can corroborate the other against loss of this net.
5. The [clock study](../docs/RF-COUNTER.md) still requires an effective ÷8 for the 72 MHz simulation. This experiment uses that convention. No second divider has been identified. The 100 µs simulation slice cannot measure the physical clock threshold.

### Envelope and protection branches, page 15

TP5 is **before** D11 (1N34A). C12 is 1 nF. R26 is 22.1 kΩ in series with R27 ∥ R28 (90.9 kΩ ∥ 33 kΩ). The idealized discharge time is 46.3 µs. The divider feeds three paths.

* U29, D10, Q4, C13 (100 nF), R30 (2.2 MΩ), U30, R80, D23 and U35 produce PW_IN_PEP at TP6. The nominal 220 ms peak decay can outlast many counter windows.
* U22A/B controls [ALC](ALC-FEEDTHROUGH.md). The fast input comes from the same rectifier.
* U28 compares the fast envelope with the TP15 reference annotated 1.95 V and 85 W. Its output at TP4 reaches the [analog bias sum](BIAS-READINESS.md) through D7. D1, C1, R1, D2, R2 and U23A produce the active-low /PW_IN_PROT report at TP12. A fault after the split in the AN4 peak stage can spare this path. Loss before D11 can blind both.

U27 instead uses the PA forward/reflected network. D6 reaches the bias path and D4, C5, R3, D5, R6 and U23B feed /SWR1_PROT at TP13. Its pickup is separate from TR1, but an isolated downstream path can produce no indication. Both reports are threshold alarms. Inactive alarms establish no upper bound low enough to prove RF absence.

## Stock application results

The [capture](../c-lab/counter_source.py) restored the same 7.140 MHz keyed snapshot for four 700 ms trials per package, CAT off. It requested 14.060 MHz while keeping downstream readings high and independently varying digital pulses and AN4. Each branch recorded 700 input conversions. The first two counter windows were excluded from window statistics. These trials do not characterize cold acquisition, operation with every detector low or receiver sensitivity.

| Counter | AN4 code | Changed to 20 m filter |
|---|---:|---:|
| Present | 100 | 37/37 |
| Present | 0 | 37/37 |
| Absent | 100 | 0/37 |
| Absent | 0 | 0/37 |

The two pulse-present timings matched within each build (99.5–241.5 ms across builds). The [pin survey](PINS.md) shows RC3, RD8, RD0 and AN4 use throughout. Only the 2011 2K drawing establishes actual wiring.

| Profile family | Builds | 4 ms open, ×2 | 8 ms open, ×1 |
|---|---:|---:|---:|
| 2K-FA | 6 | 6 | 0 |
| 1.3K-FA | 13 | 11 | 2 |
| 1.5K-FA | 13 | 8 | 5 |
| 1.5K Taurus | 4 | 4 | 0 |
| 1K Taurus | 1 | 1 | 0 |

These nominal gate widths derive from 8/1 or 16/2 half-millisecond open/reset intervals. The seventh long-gate package beyond the earlier 25-build study is 17_04_20_A.pk3. The non-Taurus 1K-FA is outside this collection.

### Comparator cross-check

The existing [pin qualification data](reset-study/pin-gates.csv) show CPU1 withdrawing bias in 37 drive tests. Fourteen SWR paths were classified as pin alone. Fifteen responded in that stimulus, including 29_07_19_A.pk3 whose additional comparison was satisfied. All 37 responded in the combined test. In the [separate keyed replay](pa-full.csv) with forward readings present, 35 responded to the SWR pin and all 37 to the combined case. The two pin-only nonresponses there were 14_10_15_A_15s.pk2 and 31_07_18_C_15s.pk2. This difference illustrates the importance of measurement context. CPU pin injection exercises software, not analog protection latency.

## Low-power uncertainty

The optional [D11 model](../simulator/input_envelope.py) solves mean diode current against the divider load for a sinusoid using 256 phase samples. It assumes a stiff sample source, nearly constant C12 voltage per RF cycle and a Shockley current law. Each of nine parameter pairs is independently fitted to the single drawing point of 1.5 V at 50 W. The saturation-current scenarios (0.1, 1 and 5 µA) and exponential voltage scales (30, 40 and 50 mV) are exploratory. The [1N34A data sheet](https://my.centralsemi.com/datasheets/1N34A.PDF) does not identify this installed part's small-signal curve. Transformer loading, frequency, temperature, diode capacitance and transient charging are unresolved.

The earlier ideal square-root model produced one code at 60 µW. All nine nonlinear cases rounded to zero there. The first positive tested points ranged from 3 to 30 mW. The middle scenario first produced one code at 5 mW. These are selected grid points, **not a measured floor, error bound or counter threshold**. Simulated 85 W voltages span about 1.98–2.02 V, so fitting 50 W does not exactly reproduce the second annotation. The optional input model feeds AN4 only. It leaves the original defaults, comparator and ALC models unchanged.

## Read-only diagnostics

The [observer](../c-lab/input_history.py) requires consecutive open counter samples, progressing AN4 conversions and healthy processors. It reads fixture inputs, not a new stock protocol. Each of [259 replacement-pair trials](bounds-study/input-history.csv) starts a separate pair and observes 40 ms at 500 µs intervals. Counter pulses and pickup loss are explicitly injected. There is no physical measurement or routing permission.

| Imposed case | Result in all 37 profiles |
|---|---|
| 1 W input with pulses | Both active |
| Carrier ended with stored peak, or continuing input with pulse path lost | Envelope only or decay |
| Pulses with AN4 stuck low | Counter only |
| Shared pickup lost with downstream signal | Other activity |
| Shared pickup lost with no downstream signal, or genuine no drive | Indeterminate |

A discrepancy is a diagnostic clue, not a component diagnosis. The observer cannot distinguish common loss from no drive. Neither a quiet interval nor agreement among these channels should be interpreted as proof that the input is safe. The [switching qualification gap](SWITCHING-QUALIFICATION.md) remains open.

### Repeat offline

Use the native graphical pair setup from [RF qualification](RF-QUALIFICATION.md). From c-lab, only the first command needs private packages. The second refreshes the diode and input-history evidence files.

```text
python counter_source.py FIRMWARE_DIRECTORY OUT/counter-source.csv
python input_trials.py
python -m unittest test_input_study
```
