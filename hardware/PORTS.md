# PORT reads, interrupt service and fault handling

[RA14 and RA15 protection timing, PTT scheduling and routing across 37 builds](PROTECTION-TIMING.md)

[Hardware reference](README.md) · [PORT sites](port-study/port-sites.csv) · [Interrupt vectors](port-study/vectors.csv) · [Stock vs replacement](port-study/parity.csv) · [Peripheral comparison](port-study/resources.csv)

This study covers 37 labelled application pairs, including six 2K pk1, 13 pk2, 13 pk3, four Taurus pk4 and one Taurus pk5. Some packages share processor images. No original non-Taurus 1K was tested. Everything ran offline in Startup Lab. These results cannot establish safe operating limits, wiring on an unseen PCB or suitability for flashing a real amplifier.

## What the processors read

The simulator reached all 890 sites identified by the scan and serviced all 512 identified application vector entries. Those counts include each package separately. 383 sites are direct loads. The other 507 are CPU2 calls to a shared indexed read routine. Counting only load addresses would hide which pins the caller actually checks.

| Processor | Input | Sites | Packages | Observed use |
|---|---|---:|---:|---|
| CPU1 | RA14 | 148 | 37 | Active-low drive protection, four timer checks per build |
| CPU1 | RA15 | 148 | 37 | Active-low SWR protection, four timer checks per build |
| CPU1 | RB10–14 | 37 | 37 | Panel key scan |
| CPU1 | RC3 | 3 | 3 | Additional direct sample of the counter input in 02_12_20_C.pk2 and .pk3, and 09_03_21_A.pk2 |
| CPU1 | RD9 | 14 | 2 | Seven timer checks each on 14_10_15_A_15s.pk2 and 31_07_18_C_15s.pk2 |
| CPU2 | RF12 and RD14 | 161 each | 37 | PTT1 and PTT2 |
| CPU2 | RE0–3 and RE4–7 | 74 each | 37 | Both parallel BAND DATA nibbles, exercised by selecting the radio mode and changing the bus |
| CPU2 | RG15 | 37 | 37 | Remote sense, see [power control](CONTROL.md) |
| CPU2 | RD12 | 33 | 31 | 31 IC5 samples plus two direct fallback reads on the early pk2 pair |

The RC3 result concerns explicit PORTC instructions. Peripheral clocks, captures, ADC inputs, alternate functions, expanders and LAT reads are outside the definition of a PORT read. CPU2 RA14 is AL_3KW in the [2011 2K drawings](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf). No stock PORTA check on CPU2 was identified, even when varying the pin. A hardware interlock could act independently.

**Interrupt inventory.** Every CPU1 image has entries for vector 0 (core timer), 5 (IC1), 24 (UART1), 31 (SPI2) and 32 (UART2). Every CPU2 adds 9, 13 and 17 (IC2–4). The 31 smaller packages also have 21 (IC5). That gives 185 CPU1 and 327 CPU2 entries. The capture experiments include injected flags. A serviced interrupt establishes dispatch, not a working external transducer. No stock INT3 or INT4 handler appeared. The stock protection inputs are polled inside the core timer interrupt. The replacement CPU1 uses distinct external interrupts.

## Checks missed by ordinary operation

Startup, serial, capture, PTT and fault-free keyed runs missed **222 of the 296 RA14/RA15 sites** and **12 of the 14 RD9 sites**. The initial sample is only part of each state machine. Brief assertion, clearing, retriggering and delayed release reach other branches.

* In 08_06_26_A_V3.pk2, CPU1 +30E8 reads RA14, +3128 checks persistence, +314C samples after the clear interval and +3164 handles another assertion. The corresponding RA15 sites are +3208, +324C, +3274 and +328C. See [warning codes](CONTROL.md).
* In July 2018 pk2, +3148 through +3238 sample RD9. The staged tests use 1000 and 3000 timer counts with 500-count recovery checks. Releasing after 1300 simulated ms exposed the late clear path. The two early pk2 builds displayed ALARM AMPLIFIER. The 2K drawing labels RD9 FAN5_SPIN. Its actual source on these smaller boards remains unknown.
* Five packages have a further pair of PTT reads reached by injecting SPI type 0x23 with bits 15–12 set to E. They are April 2026 V3 pk2 and June 2026 V3 pk2, V3 pk3, Taurus pk4 and Taurus pk5. In June V3 pk2 CPU2 +56AC and +56C0 call +6114, which reads at +612C. This is a synthetic alternate fan-control branch. Natural entry has not been demonstrated.

### Matched stock tests

All runs start from a virtual keyed state with CPU1 RF1 low. RF1 high requests bias release. It cannot establish actual transistor bias, RF extinction, relay safety or STANDBY. Numbers below are endpoint observations, so a shorter excursion could be missed.

| Stimulus | Simulated ms | RF1 high |
|---|---:|---:|
| Keyed control | 4500 | 0/37 |
| CPU1 RA14 low | 1800 | 37/37 |
| CPU1 RA15 low, AN1 = 8 | 1800 | 35/37 |
| AN1 = 160 alone | 1800 | 10/37 |
| RA15 low and AN1 = 160 | 1800 | 37/37 |
| RD9 low | 4500 | 2/37 |
| CPU2 RA14 high | 1800 | 0/37 |
| CPU2 RA14 low after 50 ms high | 1800 | 0/37 |
| CPU1 AN5 = 320 | 3500 | 26/37 |
| Increased current with forward channels at zero | 4500 | 34/37 |
| SPI link interrupted | 1300 | 0/37 |

The October 2015 and July 2018 pk2 images kept RF1 low with **either** RA15 alone or increased reverse ADC alone. Combining them raised RF1 on both. This establishes the difference at the tested levels. It does not prove a universal logical AND over all operating conditions.

For short pulses we asserted the pin for 6 ms, cleared for 3 ms, asserted again for 4 ms and waited 650 ms. With normal reverse ADC, no build ended with RF1 high for the SWR pulses. With AN1 held at 160, the same seven builds ended high with or without the pulses. The sustained reverse-only test reached ten by 1800 ms. A late response under continuous reverse power cannot be attributed to the short digital pulse alone.

[Main endpoints](port-study/port-states.csv) · [Brief pulses](port-study/extra/port-states.csv) · [Reverse only](port-study/reverse/port-states.csv) · [Peer alarm](port-study/peer/port-states.csv)

## SPI message 04

The meaning depends on the model. [CPU1 receive locations](port-study/peer04.csv) were found by injecting 2500, 7500 and 10000 and matching aligned RAM words across all three states. [Measurements screen readings](port-study/rail04.csv) come from executing both original applications without injecting that message.

* **All six 2K builds** retain ten bits. With CPU2 AN5 stepped through 0, 93 and 186 the transmitted field followed those codes and CPU1 showed +0.0, +0.5 and +1.0 Vdc respectively in the first auxiliary voltage field. In 13_08_20_D.pk1, CPU2 +2774 stores the averaged reading and +4380…+439C sends it. CPU1 +2140 stores the masked value at RAM 0x2D0. +144DC passes it to +73FC. The displayed tenths follow `(537 × N + 5000) // 10000`. +144E4 stores the result at RAM 0x2C2 for the LCD path at +FA14…+FA34. This identifies a measurement, not an alarm threshold.
* **October 2015 and July 2018 pk2** send the RD12 duty fraction scaled to 10000. CPU1 stores 16 bits at 0x2C8 and 0x2DC respectively.
* **Other 29 smaller builds** serviced IC5 but did not send 04 in the [edge trials](ANALOG.md#cpu2-rd12--ic5). They still accepted the injected 16-bit field. No direct GP-relative read of that storage was found in any of the 31 smaller builds. Indirect access remains possible.

## What removes bias

On the 2011 2K drawing, follow CPU1 RF1 through the /BIAS buffer U13 and the /ON_BIAS request to page 15. The drive and SWR comparators feed the bias control through D6 and D7. U22C/D and Q2/Q3 are in the bias drive path. Separate diode, resistor, capacitor and 74HCT14 paths produce the two active-low CPU inputs. A comparator can therefore inhibit bias before a warning input has qualified. A CPU poll interval alone is a poor estimate of the hardware cutoff delay.

For the indicated 1 kΩ, 4.7 kΩ and 470 nF network the ideal charging time constant is about 0.39 ms and discharge about 2.21 ms. These are not switching delays. Diode drops, actual logic thresholds and board revisions matter. The [comparator model](../simulator/comparators.py) keeps user-selected pin delays, pin holds and bias holds separate. With analog protection and the PA model active, a raw inhibit now cuts simulated quiescent current as well as RF output, even while the MCU pin is pending. The external exciter can persist. SWR uses the simulated load as a stimulus and does not solve detector collapse after bias removal. The simulator does not assign RA7 a physical function or infer bias voltage from a potentiometer command.

## Optional supply models

In RF & I/O, use the PA simulation controls, choose the PA module and click **Apply simulation**. Generic retains the previous adjustable dynamics. **Release ADCs** returns control to the original simulated inputs. The module choice belongs to the PA simulation and is independent of the older simple supply selector. No physical module is inferred from a package name. Applying a configuration creates a new virtual module and clears its latch state.

| Source | Programming window | Rated current | Setup / rise | Simulated current limit |
|---|---|---:|---:|---:|
| [Mean Well RSP-2000-48, p. 2](https://www.meanwell.com/Upload/PDF/RSP-2000/RSP-2000-SPEC.PDF#page=2) | 19.2–55.2 V | 42 A | 1500 / 60 ms | 44.1 A |
| [Mean Well RSP-3000-48, p. 2](https://www.meanwell.com/Upload/PDF/RSP-3000/RSP-3000-SPEC.PDF#page=2) | 9.6–56 V | 62.5 A | 1000 / 80 ms | 62.5 A |

The [module model](../simulator/rsp.py) uses full-load timing examples, a linear 48 V rise and the selected fall constant. Setup follows PA module power independently of RF0. Interrupting PA power alone models 10 ms hold-up while logic stays awake. Removing whole-board mains immediately stops execution. The simulated overload ceiling converts the lower end of the rated-power protection range at 48 V to a fixed current. Board current limiting can act first. After 5 s at overload the module latches off unless the continuous 3000 option is selected. A simulated rail at or above 57.6 V also latches off. Normal programming cannot reach this level. Cycling RF0 does not clear the latch. Remove PA power for longer than hold-up and restore it. The board's injected thermal and fan alarms inhibit output while asserted.

DC OK means loaded voltage within 10% of target in this fixture. It is a diagnostic estimate, not a measured alarm threshold. It drives no CPU pin. The stock tests above used controlled ADC values independently of these module approximations.


## Replacement comparison

[222 replacement trials, including 148 original comparison cases](port-study/candidate-fault.csv) use the compiled C pair with a 7.1 MHz synthetic TX load on each profile. These are **different observables**. Stock trials measure RF1. Replacement trials measure a latched software fault and the virtual PA bridge. The replacement deliberately keeps physical permit at zero and RF1 high even when the bridge indicates 400 W. The [comparison](port-study/parity.csv) flags differences for investigation. Agreement does not prove equivalent timing, wiring or protection.

* CPU1 drive and SWR assertions each entered FAULT with zero simulated watts by the first 5 ms sample on all profiles. INT3 or INT4 counted the corresponding edge. The SWR-only result differs from the two early pk2 packages.
* RD9 low left the replacement in TX on all profiles. The two older pk2 images responded in the stock test.
* CPU2 RA14 falling previously triggered an extra shutdown in the [original replacement trials](https://github.com/danweecc/SPE-Startup-Lab/blob/5b619a1/hardware/port-study/candidate-fault.csv). The [separate peer supervisor and supply comparison](SUPPLY-FAULTS.md) now distinguish CPU1 protection, a virtual interlock and the optional 2K alarm input.

[Resource comparison](port-study/resources.csv) joins the new site and vector survey to the [existing seven-stage I/O survey](io-coverage.csv). A blank candidate field indicates no matching bank observation in that survey. A populated field cannot establish that the correct bit was used or a handler ran. Core timer is unmapped in that comparison. CPU1 PORTB, CPU2 PORTD/E/G, input capture banks and UART1 deserve separate follow-up. The keyboard and radio interfaces in the replacement can use simulated paths.

## Reproduction

Use the project dependencies and a local collection with all 37 known packages. From the repository root, point FW at the collection and create a separate results directory. The example uses PowerShell. For a firmware-free check run the last two commands only, omitting the directory argument to port_compare.py. The unit tests always check the published CSVs.

~~~powershell
$env:SPE_FAST = 'native'
$env:PYTHONPATH = (Get-Location).Path
$out = Join-Path $env:TEMP 'spe-port-study'
python fast_blocks.py
python simulator/port_sweep.py "$env:FW" "$out"
python simulator/port_sweep.py "$env:FW" "$out/extra" --extra
python simulator/port_sweep.py "$env:FW" "$out/reverse" --reverse
python simulator/port_sweep.py "$env:FW" "$out/peer" --peer
python experiments/band_ports.py "$env:FW" "$out"
python experiments/port_special.py "$env:FW" "$out"
python experiments/port_report.py "$env:FW" "$out" "$out"
Push-Location c-lab
python -c "from build import build; build(watch=True,quiet=True)"
python fault_parity.py "$out/candidate-fault.csv"
Pop-Location
python simulator/port_compare.py "$out"
python -m unittest test_port_study test_rsp test_pa_supply
~~~

The [observer](../simulator/port_trace.h) records physical PORT reads by PC, address, size and helper return address. The [scanner](../experiments/port_report.py) checks direct loads, a known indexed helper signature and jump stubs at offset 0x200 + 32 × vector for vectors 0–63. Offsets are relative to application base 0x9D000000. M means CPU1 and P means CPU2. The first linear ERET is an approximate handler boundary, not a call graph. The mask heuristic checks nearby extraction instructions. Coverage is complete for these identified patterns and observed reads. An unexecuted computed address, an alternate vector table or an unseen hardware state can escape the scan. No bootloader or real hardware was exercised.
