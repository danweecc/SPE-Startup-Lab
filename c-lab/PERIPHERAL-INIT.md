# PIC32 startup comparison and mixed workloads

This is the baseline before the [independent clock experiments and AUTO startup changes](CLOCKS.md). The register comparisons describe that earlier build.

**Simulator only.** All 37 archived package hashes were checked before running their two original applications. The corresponding AUTO Full profiles run a common replacement pair. Neither a physical amplifier nor a bootloader was used. The early non-Taurus 1K is outside this set.

## Read the evidence

[Register comparisons](../hardware/init-study/registers.csv) · [Individual write patterns](../hardware/init-study/writes.csv) · [Clock and EBase](../hardware/init-study/clock.csv) · [Interrupt priorities](../hardware/init-study/priority.csv) · [Pin matrix](../hardware/init-study/pins.csv)

The [recorder](init_matrix.py) attaches before the first guest instructions. Stock uses the configured CAT and tuner fixture to lab time 3000. AUTO uses 600 half-millisecond steps from cold start. The intervals include different amounts of background work. The write file retains the first PC, first-seen order and count for each distinct offset, width and value. SYSKEY writes are counted separately. Raw addresses are offsets from the physical SFR base 0x1F800000.

Each of 4,725 comparison rows reports the bits explicitly driven by direct or CLR, SET and INV writes. A zero mask means unknown. The conflict mask compares only bits known on both sides. These are observed write intentions. Self-clearing flags, read-only fields, protected writes and peripheral ownership can leave different hardware values. The collector covers the named control registers in the script. FIFO contents, data transfers, LAT transitions, configuration flash, unexecuted paths and an exhaustive listing of every SFR access are outside this comparison. Repeated runtime transactions can change the last observed value.

## Clock and startup contract

The [2011 2K-FA schematic](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf) shows separate 8 MHz, 30 ppm crystal references on the CPU1 and CPU2 sheets (PDF pages 18 and 26). The Y1 detail shows OSC1/RC12 on pin 63 and OSC2/RC15 on pin 64 with C32 and C33 each 22 pF to ground. This establishes the fitted reference design for those sheets. The running clock source and boot configuration still require independent evidence.

One compatible clock path is 8 MHz ÷ 2 → 4 MHz into the PLL, then ×18 and ÷1 → 72 MHz SYSCLK. See the [Microchip multiplier table](https://ww1.microchip.com/downloads/en/DeviceDoc/PIC32MX_Datasheet_v3_61143C.pdf#page=67). The [counter study](../docs/RF-COUNTER.md#clock-audit) cross-checks that model against UART divisors and the 18,000-count timer interval. CP0 Count and PBCLK both come out at 36 MHz through independent divisions. The smaller models and later board revisions remain unverified.

All 74 originals and all 74 replacement runs explicitly selected OSCCON mask 0x00180000, value 0x00080000. This selects PBCLK at SYSCLK divided by two. A 72 MHz system clock would therefore give a 36 MHz peripheral clock. This trace alone cannot establish the oscillator source, PLL settings, lock time or actual frequency. All recorded EBase values were 0x9D000000.

There is a substantial difference in how they get there. The original applications set both divider bits and clear the upper bit. AUTO clears both and sets the lower bit. The original runs each contain 20 SYSKEY writes, DMA suspend and resume commands, BMXCON changes and CHECON=3. The AUTO runs do not reproduce that setup. The simulator accepts the divider write. A physical boot would require validating the inherited clock, protected-register sequence, flash wait states, cache, vector routing and watchdog before relying on the result. See the [Microchip family data sheet, oscillator chapter](https://ww1.microchip.com/downloads/en/DeviceDoc/PIC32MX_Datasheet_v3_61143C.pdf#page=75) and [SFR map](https://ww1.microchip.com/downloads/en/DeviceDoc/PIC32MX_Datasheet_v3_61143C.pdf#page=113).

## Interrupt arbitration

Values below use priority.subpriority. AUTO values marked * assume cleared IPC fields. The CSV preserves incomplete masks as value/mask. A priority alone does not establish that a source was enabled or serviced.

| Vector | Original CPU1 | AUTO CPU1 | Original CPU2 | AUTO CPU2 |
|---|---|---|---|---|
| 0 core timer | 7.0 | 3.0 | 2.0 | 3.0 |
| 15 / 19 external protection | no explicit field | 6.0* / 6.1* | no explicit field | no explicit field |
| 24 UART1 | 2.1 | no explicit field | 2.1 | 4.0* |
| 27 ADC | no explicit field | 2.0* | no explicit field | 2.0* |
| 31 SPI2 | 2.2 | no explicit field | 2.2 | no explicit field |
| 32 UART2 | 2.2 | 4.0* | 2.2 | 4.0* |

The original CPU2 also programs capture vectors 5, 9, 13 and 17. Vector 21 is programmed in 31 profiles. AUTO drains four capture FIFOs in foreground. Several replacement priorities are programmed by SET alone. A previous loader could leave unwanted bits set. INTCON bit 12 was explicitly set on replacement CPU2, while the CPU1 trace only cleared the two external interrupt polarity bits. The simulator's routing does not prove physical multivector entry. Preserve protection preemption when addressing these gaps. Copying the stock CPU1 timer priority would change that ordering.

## GPIO directions and electrical mode

The pin matrix counts builds per pin. Across all shared direction writes there were **zero opposite directions**. The missing writes matter more. CPU1 left 246 stock input and 610 stock output selections implicit across the 37 profiles. CPU2 left 370 input and 1,020 output selections implicit. Each count is a pin in a particular build. Some stock outputs may simply park unused pins.

| Resource | Original applications | AUTO |
|---|---|---|
| CPU1 RF1 and RD0 | Outputs on 37 | Outputs on 37 |
| CPU1 RA14 and RA15 | Inputs on 37 | No explicit TRISA selection |
| CPU1 RA7 and RG14 | Output selected on 19 and 24 respectively | No explicit direction for either |
| CPU1 keypad RD10–13 | Outputs with ODCD bits 0x3C00 on 37 | Outputs on 37, open-drain mode omitted |
| CPU1 keypad RB10–14 | Inputs on 37 | Inputs on 37 |
| CPU2 RB14 and RB15 | Outputs on 37 | Outputs on 37 |
| CPU2 RD14 and RF12 | Inputs on 37 | Inputs on 37 |
| CPU2 RE0–7 | Inputs on 37 | No explicit TRISE selection |
| CPU2 RD0 | Output on 37 | No explicit direction |
| CPU2 RG0–1 | Outputs on 25 | Outputs on six 2K profiles |

The [keypad wiring](../hardware/PANEL.md) makes ODCD a concrete discrepancy. A released open-drain column and an actively driven high column can look identical to the virtual scanner. Reconcile electrical modes and latch preload before enabling any hardware outputs. The 19 builds with broad default direction writes do not establish that every affected pin drives a populated device.

## Other peripheral differences

* CPU1 I²C1, I²C2 and SPI1 baud generators match at 0x12, 0x2E and 4. The captured I²C control commands include active transfer bits. CPU2 stock programs I²C1 while AUTO leaves that setup absent.
* SPI2 framed control words match in the sampled roles. Stock CPU2 BRG is zero on 36 builds and 124 on 17_05_11_A.pk1. AUTO uses 8. The replacement frame cadence cannot be used to infer stock bus timing.
* Stock CPU1 initializes UART modes and baud generators that AUTO leaves to the virtual transport. CPU2 programs both BRGs to 233 in these fixtures. Serial parser success cannot validate the physical line settings.
* CPU1 T4CON matches at 0x800A. PR4 writes differ. CPU2 uses different timer and input capture modes. The fan model injects edges and cannot validate hardware edge selection.
* Stock AD1PCFG is 0xFEC0 throughout. CPU2 AUTO uses 0xFEF8 on 31 smaller profiles and 0xFEC0 on the six 2K profiles. AUTO uses scan interrupts and different conversion timing. The analog pin mask alone does not identify sampled channels.
* CPU1 PMMODE is 0x2D3 in stock and ends at 0x2E3 in graphical AUTO. The replacement adds wait time. No new physical display timing measurement was made.

## Combined workload and cooling

[37 runs](../hardware/init-study/thermal.csv) · [Thermal fixture](thermal_rig.py) · [Auxiliary rail evidence](../hardware/RESET-SEQUENCE.md)

The optional fixture converts +12, −12 and +5 V magnitudes to AN3–5 on the 2K using the existing nominal divider ratios. A four-rotor model uses the actual PWM compare registers, a nominal 3,000 RPM maximum, an 80 ms rotor time constant and two tach pulses per revolution. IC1/2 follow OC1 and IC3/4 follow OC2 on dual-output profiles. A single active output drives all four simulated rotors elsewhere. These are assumptions. The heat state is in sensor counts. It is driven by a seeded loss term and fan flow. It is not a calibrated temperature or a measured thermal time constant.

Each graphical run performs a probe tune, two menu saves, CAT changes, two PTT cycles without live drive, thermal changes, a stalled rotor and a cold restart with the saved medium. The runs cover 185.7565 simulated seconds in aggregate, 4.890–5.172 seconds per profile. Every run detected the stalled rotor. Six ended with HOT alone and 31 also latched LINK. The additional link bit warrants a timing trace before attributing it to a separate fault. This is a short mixed regression. Multi-hour endurance, real thermal calibration and arbitrary reset timing remain open.

## CAT

[Frequency replies](../hardware/init-study/receivers.csv) · [Power management](../hardware/init-study/radio.csv)

The frequency test substitutes configuration words on the simulated SPI2 link, injects serial frames and reads CPU2 frequency reports. All 1,828 supported serial cases matched across both inputs. The remaining 160 rows have no serial frequency fixture, including disabled choices, parallel band data and SPE. The tests use a fixed rate index and known messages. They do not validate real radios or every baud and cable combination.

The separate power suite ran 473 trials including repeats, with 419 distinct result rows. FLEX, Kenwood and Yaesu model 13 cover both inputs across 37 builds. Addressed Icom uses both inputs on 18 compatible profiles. The suite includes late replies, invalid ASCII or unrelated CI-V responses, dropped restore traffic and operator edits. It observed 356 confirmed returns, 111 operator-edit outcomes and six intentionally suppressed low targets on the July 2018 profile. The expanded scenarios rotate by profile, input and family.

## LCD scheduling

The combined run exposed a foreground instruction-budget overrun when composition coincided with configuration, storage or telemetry. AUTO now defers composition during those operations, keeps servicing the PMP timeout and avoids composing another frame while a previous page cannot accept a submission. The glyph renderer uses at most two clipped XOR byte writes per six-dot row. A native comparison against the old pixel loop passed 63,488 combinations including the right edge and guard bytes.

[Instruction counts](../hardware/init-study/lcd.csv) use translated block lengths for named functions. They exclude callees outside those ranges and are not physical CPU cycles. The measured first frame moved from 343.5–348.5 to 369–369.5 ms. The next changed frame improved from 177.5–195 to 158.5–163.5 ms. The mixed telemetry test observed an updated frame by 100 ms and a protection response by 0.5 ms with contacts already open. No PMP overruns occurred.

A frequency update used 522 data writes, 85 command writes and 3,082 posted data-register reads. A data-only DMA burst would still need status checks, command boundaries and bus arbitration. DMA and interrupt-driven PMP remain unimplemented and unbenchmarked. The original DMA suspend writes do not establish that it used DMA to draw the LCD.

## Reproduction

Run from c-lab after the [AUTO Full setup](INTEGRATION.md). Set the PowerShell variable $library to your private folder of matching packages. Use a fresh results folder. The original application trace requires the packages. The remaining checks run without them.

~~~powershell
$out = "./private/initialization"
python init_matrix.py $library $out
python auto_radio.py "$out/radio.csv"
python init_radios.py "$out/receivers.csv"
python lcd_cost.py "$out/lcd.csv"
python init_soak.py "$out/thermal.csv"
python qualify.py "$out/proof" --built --groups full lcd entry full_tune
Get-ChildItem "$out/proof" -File | ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination "$out/proof-$($_.Name)" }
python check_init.py $out
python -c "from build import command; command('cc','-O2','glyph_test.c','-o','build/glyph_test.exe')"
./build/glyph_test.exe
~~~

To verify the checked-in evidence without the native build tools or firmware, run `python check_init.py` in c-lab. This also regenerates pins.csv from the recorded register masks.
