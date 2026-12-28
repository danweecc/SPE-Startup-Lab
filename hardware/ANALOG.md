# Analog detectors, PA gain and cooling

[Hardware index](README.md) · [Measurement chain](RF-CHAIN.md) · [Offline coverage dashboard](coverage.html) · [2011 2K schematic set](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf)

The 37 application pairs include six 2K, 31 smaller packages and no original non-Taurus 1K. Numbers below describe virtual inputs and executed application code. Physical component values are drawing references for the 2011 2K. Test fixtures do not establish safe levels, fault thresholds, PCB population, or calibration for any particular amplifier. All runs were offline.

## Why AN8 exists

**On all six 2K builds CPU1 uses the analog peak detector to calculate PA gain on the first DISPLAY page.** The normal PA OUT row instead responds to the digital peak of AN0. The two channels can diverge on a changing envelope.

[ADC and RAM dependencies](an8.csv) · [222 page comparisons](an8-lcd.csv) · [Replay](../experiments/an8_trace.py)

CPU1 AN8 (RB8, pin 32) is PD1_PEP on sheet SCE-PE000083 M1, PDF pages 15 and 18. CPU2 AN8 is a different input, TMP3 on this drawing. At fixed AN0/1/2/3 of 180/8/180/8, six independent trials per package varied AN8 and AN4, starting from the same keyed 40 m snapshot. We sampled the normal screen, pressed DISPLAY, then read the page 850 simulated ms after the key operation.

| 2K build | AN8 = 180, AN4 = 100 | AN8 = 320, AN4 = 100 | AN8 = 180, AN4 = 0 |
|---|---:|---:|---:|
| 17_05_11_A | 15.3 | >20.0 | >20.0 |
| 16_03_16_A_3s | 14.2 | 15.0 | --.- |
| 11_10_17_C_3s | 14.9 | 15.0 | --.- |
| 13_08_20_A, 13_08_20_D, 08_06_26_A | 15.0 | 15.0 | --.- |

With AN8 = 73 and AN4 = 100 all six showed <10.0. Doubling AN4 from 100 to 200 at AN8 = 180 also pushed all six below 10 dB. These are intentionally independent detector values. No corresponding physical input power should be inferred.

### The misleading 15.0

On August 2020 D pk1 CPU1 the converted output peak is at RAM 0x2E8 and the input term at 0x2EC. +76BC…+7708 constructs the unsigned gain ratio at 0x2E2. Output below 11 gives zero. Insufficient input gives 65535 and otherwise the calculation is min(65535, output × 100 // input). +B1B4 and +14978 read the result during DISPLAY. Offsets are relative to 0x9D000000.

At AN8 = 180 the ratio was 3177, equivalent to about 15.02 dB. At 320 it was 10059, about 20.03 dB. The formatter at +59B4 checks input validity separately, including an input minimum of 21, then checks the 1000–10000 interval. The lookup table itself is shorter on the later builds. At +5A90 on August 2020 D the search starts at index 50, corresponding to 15.0 dB at a ratio of 3162. All five post-2011 tables end there. The 2011 table continues to index 100 (20.0 dB, ratio 10000). For example the 2016 ratio of 8481 is within the nominal limits but still displays 15.0. The high overflow string at +170F4 reads **15.0**. The same three adjacent display strings are present in the five post-2011 packages. May 2011 uses **>20.0**. A remote reader cannot distinguish an ordinary 15 dB measurement from saturation or that high fallback by the text alone. A new telemetry format should carry validity and range flags.

### The 31 smaller builds

All 37 produced the linear conversion floor(1000 × AN8 / 310) and a separately scaled power result. The four stimuli gave 0, 235, 580 and 1032 in the linear field. On June 2026 V3 pk2, +16798 and +167A4 store the linear and power results at 0x33C and 0x346. The extra gain word and its two observed display readers occurred only in the six 2K builds.

On the other 31, changing only AN8 left both sampled screens unchanged. No direct GP-relative consumers of those two final halfwords were identified there. The survey compared the first 8 KiB of RAM, retained halfwords with at least three different values and instrumented direct loads of derived halfword fields. It can miss aliases, indirect references, intermediate register uses and branches outside the tested states. The ADC is active. Its further purpose on smaller boards is unresolved. RF1 was already high at the DISPLAY endpoint on the four September and December 2020 pk2/pk3 packages for every vector, with no AN8-dependent change.

## Try the analog detector

1. Launch the panel with a local stock package. Start with a 2K package and a virtual 50 Ω termination. Use the RF bench's **Detector → 2K analog** option, then apply the source. This is opt-in. Ideal and noise profiles remain available.
2. Use **Memory → Motherboard inspector** to compare CPU1 RB0, RB4 and RB8. In a simulated transmission remove the virtual drive. The direct output envelope falls rapidly while the two peak capacitors discharge more slowly. Use the replay CSVs to see sub-second events that the inspector's host refresh may miss.
3. In OPERATE use DISPLAY to inspect PA gain on a 2K. Compare the endpoint with the normal PA OUT reading. Test Connected, Open cable and Slow radio separately. Releasing the RF bench restores the original ADC controls.

[Model source](../simulator/analog_rf.py) · [Radio response](../simulator/radio_alc.py) · [ALC input 1](analog-loop.csv) · [ALC input 2](analog-loop2.csv)

The two meter planes each have forward and reverse pickup models. The input is forward watts and the magnitude of the reflection coefficient at each plane. Reverse power is forward power times the squared magnitude of that coefficient. Both planes presently use the same forward power. Insertion loss, network circulating power, directivity and mismatch-dependent transformer behaviour remain unmeasured.

* SCE-PE000085, page 33, supplies the 1N34 pair, 0.6/0.9 V at 90 W, 1.87 kΩ series resistors, unequal dividers, 5 kΩ trims, 220 pF and 10 nF stages. The code follows the [existing loaded pole model](../simulator/detector_audit.py) with a 100 kΩ load and effective 21/11 nF final capacitances. The second meter uses the same approximation. Backward Euler steps of at most 50 µs solve the coupled capacitor nodes with a one-way recharge clamp.
* The default 35 mV soft knee, central trim, 3.3 V ADC reference and ideal recharge are assumptions. The soft knee interpolates between square-law and linear detection. It is not a fitted 1N34 curve. Steady reference outputs are 186 and 279 counts. Do not fit stock firmware calibration to this fixture.
* On page 15, U25/Q1 and U29/Q4 charge separate capacitors. R5/C4 and R30/C13 are both 2.2 MΩ and 100 nF. Their nominal discharge constant is **220 ms**. The fixture uses the higher of the incoming voltage and the previous voltage times exp(−Δt/220 ms). The idealized input reference is 1.5 V at 50 W. A 220 ms interval without drive leaves roughly 36.8% of peak voltage. The LCD hold and the ADC averaging windows are separate.
* The new detector generates the ADC inputs. The existing optional hardware comparator model remains separate and consumes its own drive/SWR stimuli. Protection timing is not an output of a transistor-level simulation.

## ALC and two inputs

Page 15 shows the input detector signal feeding the feedback circuit, a buffered ALC_LEVEL reference, U22A/B and the DG201A routing switches. The simulator uses the stock P0 wiper and RG0/RG1, a divider-based target, the previous held input voltage and a synthetic negative-feedback radio. It limits the simulated ALC voltage to −4…0 V, assumes 10 dB/V radio response and uses a 15 ms delay for Slow radio. These parameters are illustrative. The model does not simulate all op-amp limits, diode drops or cable impedances.

For each port, 37 builds ran three independent 60 W virtual drive requests at 6 dB gain with a 50 Ω load and zero L/C. Five samples per run give **1,110 observations** across both ports. The source was muted at 900 ms. At that endpoint IN1 selected RG1:RG0 = 10 and IN2 selected 01 on all builds. P0 ranged from 49 to 109. Open cable retained 60 W, while Connected and Slow radio converged to 22.852–47.900 W depending on the build. IN1 and IN2 agreed for every matched endpoint. This validates routing under the modeled feedback law. It cannot predict actual radio power.

For June 2026 V3 pk2 on IN1, Connected gave 22.852 W drive, 90.975 W forward and −0.4192 V at 900 ms. The LCD still showed 163 W pep. Open cable displayed 174 W pep. By 1120 ms the direct detector read zero in every run while AN8 retained a nonzero value. Peak history and the choice of analog calibration both matter when comparing the LCD to instantaneous modeled power.

## Cooling and capture

There are three separate questions here. Which interrupt does the processor service? What does the firmware calculate? Where does the physical wire terminate? The results below keep those questions separate.

### CPU2 RD12 / IC5

[Duty sweep](duty.csv) · [Replay](../experiments/capture_duty.py) · [IC1–4 status bits and PWM responses](RF-CHAIN.md#cooling-and-capture-feedback)

The previous simulator latched IFS0 bit 21 without dispatching the IC5 vector. Both the Python and native loops now service CPU2 vector 21. The original 629-stage fan experiment was repeated with identical results. Its flag-only omission test cannot establish what IC5 does with valid edge timing.

The new replay supplies high, low, high RD12 samples with TMR2 counts 100, 350 and 1100 for 25%, or 100, 850 and 1100 for 75%. It also tries continuous low and high. This directly stimulates timer samples and flags, without asserting physical capture precision.

| Group | Stock behaviour |
|---|---|
| 2015 and 2018 1.3K | IC5CON 0x8286. SPI type 04 carried 0, 2500, 7500 and 10000. |
| Other 29 smaller builds | Same configuration and 420 serviced interrupts per pulse trial. No type 04 report observed. |
| Six 2K | IC5 disabled. No servicing. Type 04 stayed zero with AN5 held at zero. [AN5 drives the auxiliary voltage field](PORTS.md#spi-message-04). |

In July 2018 pk2 the first edge must be high. CPU2 +41CC…+4248 uses 10000 × (second − first) // (third − first) for a valid ordered triplet and resets the accumulator. With too few samples it uses RD12 to choose 0 or 10000. +4270…+4280 sends the field. In a paired comparison the CPU1 word at RAM 0x2DC changed from 2500 to 7500. +2144 stores it. No downstream GP-relative load was identified. June 2026 V3 CPU2 +1D58…+1DDC instead leaves the first three samples in RAM in this test. Every smaller build finished the pulse trials with its sample count at three. That endpoint alone cannot show whether the buffer was reset during the run. The edge source and its intended load on the smaller board are unknown. Keep this distinct from the four tachometer bits in type 07.

### FAN5 and power supply fans

[Receive trials](rd9.csv) · [Keyed trials](rd9-tx.csv) · [Pin replay](../experiments/rd9_trace.py)

The 2K drawing on pages 8, 14 and 18 routes FAN5_SPIN to CPU1 RD9. That pin can serve as IC2. **None of the 37 enabled CPU1 IC2 in the tested states.** A 5.5 second replay tried idle, continuous virtual tach, a stall after 1.2 seconds and continuous low. No receive warning was observed. While keyed, only October 2015 and July 2018 pk2 gave ALARM AMPLIFIER with continuous pulses or low. Both have direct PORTD bit 9 tests. Neither gave that warning in the short run followed by a stall. The signal on those two boards behaves as an active-low fault input in this test. Its actual source is unknown.

On the reference 2K, CPU2 RF0 goes to ON_3KW. Sheet SCE-PE000075 A on page 4 shows J3 pin 4 feeding the ULN2003, including the supply fan control at J4 and FAN_FILTRI_ACC. Sheet B on page 5 shows a TQ2-12V relay, two fan connections, two pulse-conditioning paths, 4011 gates and a BC547B output. R3/C3 and R6/C4 each give a 330 ms RC constant. This is a nominal decay constant, not a measured fault delay.

In the board controls, **2K fans follow RF0** models this command on recognized 2K pairs only. It supersedes the independent **FAN5 RD9** stimulus while enabled. **Stall 5**, **Stall PSU A** and **Stall PSU B** stop individual virtual rotors. The pair indicator needs recent tach pulses from both supply fans. The original PSU fan fault injection remains an independent alarm. The new indicator does not force RA14 or assign RG13 to either motor. RPM, spin-up and the watchdog threshold are illustrative. In all six 2K runs the fixture went from zero FAN5 edges in standby to 83 by 5.1 simulated seconds after boot with OPERATE pressed at 3 seconds. Stalling A cleared pair feedback by 7.4 seconds while B continued. This verifies the model, not a physical fan speed.

## Hardware coverage dashboard

Open **Memory → Hardware coverage** or download [coverage.html](coverage.html) and open it locally. The page is self-contained. Select a package and CPU, search by net or pad and filter the evidence. For live values use the adjacent **Motherboard inspector**.

The dashboard includes 200 pins, 64 possible expander positions, 32 ADC positions and 42 peripheral entries per pair. The peripheral list is the union of banks in the existing survey. These are research records, including unpopulated candidates and repeated views of the same pad. A row count is not a percentage of hardware understood. Confirmed covers fixed package pins or a demonstrated firmware function. Reference is the 2011 drawing, Partial means activity with unresolved purpose, Inferred is a proposed assignment and Unknown includes unobserved resources. Stock and candidate activity in the same bank does not prove functional compatibility.

## Reproduction

Use the simulator repository and a local firmware directory. Rebuild the native helper after changing the interrupt dispatcher. The scripts use disposable state. Choose an empty output directory or use distinct CSV names. The dashboard generator reads the published tables and regenerates the local HTML file.

```text
python fast_blocks.py
python experiments/an8_trace.py FIRMWARE an8.csv an8-lcd.csv
python experiments/analog_matrix37.py FIRMWARE analog-loop.csv
python experiments/analog_matrix37.py FIRMWARE analog-loop2.csv --input2
python experiments/capture_duty.py FIRMWARE duty.csv
python experiments/rd9_trace.py FIRMWARE rd9.csv
python experiments/rd9_trace.py FIRMWARE rd9-tx.csv --tx
python simulator/coverage_dashboard.py
python -m unittest test_analog_rf test_core_loop test_rf_chain
```
