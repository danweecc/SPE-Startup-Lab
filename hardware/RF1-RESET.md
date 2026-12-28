# RF1 at reset and the limits of relay supervision

[Hardware index](README.md) · [Bias circuit](BIAS-READINESS.md) · [Bias recovery](BIAS-RECOVERY.md) · [Stuck contacts](CONTACT-FEEDBACK.md)

**The 2011 2K-FA schematic does not establish that the PA is inhibited while CPU1 is in reset.** RF1 becomes a high-impedance input. The external buffer stays enabled if its supply remains valid. Its input has no visible pull resistor. The simulator must preserve both possible outcomes until board evidence establishes a defined level.

This analysis is offline. It covers a CPU-only reset with the other rails present. A mains failure, brownout, bootloader execution, a different board population or a second supply sequencing independently can give a different result. No physical gate voltage, RF power or minimum safe delay was measured.

## Electrical path

Page numbers refer to the [36-page 2K-FA schematic exhibit](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf). The CPU1 sheets are SCE-PE000083 M1.

| Page | Connection | Consequence |
|---|---|---|
| 18 | PIC32MX360F512L-80 pin 88, PMD10/RF1, goes directly to /BIAS | No junction to a pull resistor is visible on this run. |
| 14, 19 | /BIAS enters U13 74HCT244 pin 11 (2A1). Pin 9 (2Y1) drives /ON_BIAS. Both active-low enables, pins 1 and 19, are tied to ground. Pin 20 takes +5 V. | The buffer is non-inverting. Its output does not automatically enter high impedance when the PIC does. The adjacent D20/D21 wake network is a different channel. |
| 15 | A high /ON_BIAS drives D9 and R24 into U22D's inverting summing node. U22D and Q2/Q3 control TP11 BIAS. | High commands inhibit. Low removes this contribution. D9 is downstream of U13 and cannot bias its input. |
| 15 | The separate overdrive and SWR paths act through D6/D7, R22/C9, U22C and R19. | They can oppose bias even with RF1 low. Neither is a reset detector. No unconditional reset clamp was identified here. |
| 3, 8, 14, 21 | BIAS is distributed to the PA module regulator and trim networks. | A released inhibit alone does not establish drain voltage, gate voltage, drive or gain. |

The [Microchip register maps](https://ww1.microchip.com/downloads/en/DeviceDoc/61143h.pdf#page=74) give TRISF = 0x313F for this part and unknown LATF contents at reset. RF1 is an input. PORTB direction starts at 0xFFFF and AD1PCFG starts at zero. The [74HCT244 specifications](https://assets.nexperia.com/documents/data-sheet/74HC_HCT244.pdf#page=6) guarantee low at or below 0.8 V and high at or above 2.0 V over the listed 4.5–5.5 V supply range. Those are logic limits, not a predicted floating voltage. [TI's floating CMOS input note](https://www.ti.com/lit/an/scba004e/scba004e.pdf) explains why a disconnected input cannot be assigned a reliable default. Leakage, capacitive coupling and prior charge can matter.

The [earlier reset bracket](p0-study/pulls.csv) gave first zero modeled PA output at 0.5 ms with RF1 held high and 9.5 ms with RF1 held low. Those times include modeled peer behaviour. Neither represents a measured electrical delay. The assumed 25 ms gap is separate from the instruction ordering below.

## What the 37 original applications actually wrote

[Trace](p0-study/reset-gpio.csv) · [Observer](../experiments/reset_gpio.py) · [Register model](../simulator/reset_pads.py)

We observed the first 20 simulated milliseconds from each application entry. The observer starts from datasheet reset assumptions. No bootloader state is supplied. The CSV events encode hexadecimal application PC offset, register offset within the port, written value and resulting pin state. Z means input or undriven, X means driven with unknown latch, H and L are known levels. The observer records the first write and state transitions. It tracks RF1 and RB14, with RB15 also checked at the end.

| Packages | CPU1 TRISFCLR mask | What follows |
|---:|---|---|
| 8 including all six 2K and the 2015 and July 2018 pk2 | 0x0002 | LATF sets RF1 high |
| 10 other smaller packages | 0x0003 | LATF sets RF1 high |
| 19 smaller packages | 0x3003 | LATF sets RF1 high |

All 37 enabled RF1 before setting the known high level. The PC offsets are four bytes apart. On June 2026 1.3K V3 these are +0xB070 and +0xB074. CPU2 also enabled the RB14/15 outputs before setting the high levels, at +0x60AC and +0x60E4 on that build. The offsets establish execution order, not pulse width. There is no evidence here that a low pulse actually reached U13. Matching register operations cannot establish that smaller boards have the same buffer or pulls. The original non-Taurus 1K is outside this study.

[Replacement CPU1](../c-lab/watch.c) now loads LATF high before clearing TRISF1. Strict CPU2 already preloads its two inhibit latches. The replacement tests check for Z then H without an intervening X or L. This closes the direction-change interval only. Code cannot control the period before its first instruction.

## Shared rail versus coil current

On page 12 the ATU drivers use two +12 V feeds, filtered by L33 and L34, with TLP127 outputs. Page 28 shows the filter-board +12 V feed through L31 to +12V_F and the optocouplers. No per-coil sense return or measured voltage across a series current shunt was identified on those sheets. Page 23 shows R35 (15 kΩ) and R38 (4.99 kΩ) dividing +12 V, buffered by U10. V+12 reaches CPU2 AN3/RB3 pin 22 on page 26. The divider predicts 2.996 V at 12 V. IPA uses a separate path to AN2. The shared measurement cannot isolate the two downstream ATU feeds.

[Original 2K replay](p0-study/aux-rail.csv) · [Stimulus](../experiments/aux_rail.py)

All six original 2K applications carried AN3 in the low field of SPI tag 03. On the measurements screen 930, 775, 0 and 930 produced +12.0, +10.0, +0.0 and +12.0 V. RF1 was low at the end of each 950 ms window. The test changed one ADC value with all other virtual rails present. It neither removed a real supply nor excluded shorter responses. The 31 smaller builds lacked AN3 in the [surveyed ADC samples](adc-survey.csv). No basis was found to treat a normal rail reading as proof of coil current or contact closure.

## Independent resets

* [SPI2](p0-study/spi-cut.csv) intercepted a real outgoing replacement firmware word from either processor under virtual TX. At 1, 16 and 31 clocked bits the model discards the incomplete frame. At 32 it delivers one word. All 296 trials ended in FAULT with no resumed power. The test assumes frame alignment returns on the next word. It does not simulate electrical clock edges or prove resynchronization on an actual bus.
* [Journal recovery](p0-study/independent.csv) uses graphics and the strict replacement pair with a disposable 120-byte ATU transaction. The explicit interrupt option requires a quiet, unkeyed pair. A CPU-only reset leaves EEPROM powered. An accepted pending page completes while the peer runs. Transfers before STOP can be abandoned. The surviving processor keeps its identity and advances its clock. CPU1 uses the existing guest journal reader while isolated from SPI. All 148 cases reached STANDBY and passed a subsequent cold reopen. Neither guest received a physical transmit permit.

| Reset point | CPU1 restart | CPU2 restart |
|---|---|---|
| Target page pending after at least one target write | Previous complete image, 37/37 | New complete image, 37/37 |
| Commit marker cleared before acknowledgement | New complete image, 37/37 | New complete image, 37/37 |

Read back after a lost acknowledgement. The journal tests use the lab's auxiliary storage fixture. They do not validate spare EEPROM on a physical board. A CPU-only reset differs from the [power-cut fixture](../c-lab/check_cuts.py), which can tear a page. Recovery runs the peer in isolation and does not advance an analog PA during the journal replay.

## Display scheduling

[Benchmark](p0-study/dirty.csv) · [Previous pass](p0-study/refresh.csv)

The plain receive display now tracks three row groups, 0–15, 16–43 and 44–63. A frequency-only update redraws 28 center rows and copies the others from the last submitted image. At most two unchanged rows are copied per pass. Other layouts and polarity changes still recompose completely. During page programming the foreground defers ordinary composition while the idle PMP pump can continue. Faults remain urgent.

All 518 screen checks passed, including comparing a partial retune with the full image after two polarity changes. Retune took 44 ms on 30 profiles and 48 ms on seven, down from 53 and 57 ms. Inversion took 117 ms. Alerts took 1 ms and maximum observed key latency remained 0.5 ms. These end at controller page selection.

## Reproduce

Use the [strict build setup](STRICT-PEER.md) and an empty output directory. Only the original traces require a local firmware collection. Run from c-lab.

~~~powershell
$env:PYTHONPATH += ";../simulator;../experiments;."
$env:SPE_FAST = "python"
python ../experiments/reset_gpio.py $firmware "$out/reset-gpio.csv"
$env:SPE_FAST = "native"
python ../experiments/aux_rail.py $firmware "$out/aux-rail.csv"
$env:SPE_FAST = "python"
python check_cuts.py --independent "$out/independent.csv"
python reset_trials.py "$out/spi-cut.csv" --spi
$env:SPE_LCD_MODULE = "LT-24064A1-603"
python check_tiles.py "$out/dirty.csv"
~~~

[Supply sequencing, watchdog evidence, SPI2 restart and meter rendering](RESET-SEQUENCE.md)
