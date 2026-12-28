# How quickly can RF return after RF1 goes low?

[RF1 at reset and the U13 input](RF1-RESET.md)

[Analog ALC, passive RF feedthrough, fine timing and TR0003 pulsed tuning](ALC-FEEDTHROUGH.md)

[Hardware index](README.md) · [Bias circuit and distribution](BIAS-READINESS.md) · [RF contacts and stock traces](RF-ROUTING.md) · [2011 2K-FA drawings](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf)

**The schematic does not establish a 6 ms hold-off.** The local trim network can recover much faster. In one illustrative case the wiper reaches +2 V in 0.43 ms after an ideal regulator step. Neither the step time nor the threshold for significant RF output is known. The interval from the processor command to actual gain remains unmeasured.

This study is entirely offline. It separates the original pin traces, circuit calculations, simulated RF envelopes and tests of the replacement C pair. No delays here are hardware operating limits.

## From CPU1 to the six PA modules

| Stage | Path and timing evidence |
|---|---|
| CPU1, pp. 18–19 | RF1 pin 88 goes low through U13 (74HCT244) to release /ON_BIAS. The name RF1 is a PIC port bit. The filter board's RF-1 coax is a separate signal. |
| Protection override, p. 15 | A high /ON_BIAS injects via D9 and R24 into U22D's inverting input. Taking it low removes that drive. U27 and U28 can still oppose recovery through D6/D7, R22/C9, U22C and R19. The 1 kΩ × 10 nF discharge scale is 10 µs after the comparators release. It is not a timer started by RF1. |
| Reference and amplifier, p. 15 | TP16 is about 1.47 V. R9 in parallel with R12 and R13 gives about 645 Ω and with C6 about 6.45 µs. The reference is already charged in normal operation. U22D drives Q2/Q3 from ±12 V. R25 is 100 kΩ. D8 conducts from a sufficiently positive TP11 into the parallel R23/C10 feedback branch. The drawing gives only R and C placeholders for those two components. Saturation recovery and the loaded rise cannot be derived. |
| Distribution, pp. 3, 8, 14, 21 | TP11 BIAS passes through the motherboard and CPU2 board distribution to S5 on the PA modules. ISO1 and U24A drive the LED branch. The LED is not a gate-voltage measurement. The drawing shows no intentional timer in the harness. |
| Local regulator, p. 7 | L1/C1 condition the bipolar S5 input. When positive, D1 powers LM723 U1. C2 is 1 nF compensation. R5 is 68.1 Ω with current sensing, C3 is 10 nF and D4 clamps the negative excursion. R1–R3 and R4 (10 kΩ NTC at 25 °C) set the temperature-dependent reference. With the indicated links fitted, D2/D3 provide the negative pull-down paths, while R6/R7 feed the 5 kΩ trims on recovery. |
| Gates, p. 7 | JP3 → R8/R10/C4 → R9 and JP2 → R12/R11/C5 → R13 feed the two halves of Q1. R9 and R13 are 1.05 kΩ each. Both wiper capacitors are 47 nF. The RF transformer, coupling capacitors and gate network also influence transient response. S7 separately supplies the drains. A warm, powered drain rail is a different case from cold startup. |

The [Analog Devices OP470](https://www.analog.com/en/products/op470.html) specifies typical slew of 2 V/µs. A 20 V excursion at that rate takes 10 µs in isolation. It does not bound a saturated, externally compensated controller. The [TI LM723](https://www.ti.com/product/LM723) specifies 9.5 V minimum input. Because its supply is switched through D1, treating the regulator as continuously ready can underestimate recovery. The [MRF151G data sheet](https://cdn-qa.macom.com/datasheets/MRF151G.pdf) defines threshold under a particular drain-current test. RF peaks can cause conduction before the DC wiper reaches a nominal threshold. The earliest conducting module matters, even if the other five recover later.

### A reproducible first-order estimate

For a trim fraction x measured from the top, the rising-path resistance above the wiper is 3920 + 5000x Ω. Below it is 4750 + 5000(1−x) Ω. The unloaded wiper time constant is 47 nF times their parallel resistance. It ranges from about 131 to 161 µs. The 1.05 kΩ gate feed is downstream of the wiper capacitor.

For an illustrative −10 V input, 0.65 V diode drop, settled negative initial condition and instantaneous +5 V regulated output, the model uses the settled negative divider voltage Vi and the positive divider voltage Vf. For Vi < V < Vf the elapsed time is τ ln((Vf−Vi)/(Vf−V)). The negative divider excludes R6/R7 because the diodes clamp the tops of the trims. These examples ignore regulator startup, RF drive, asymmetry between halves, temperature, source loading, parasitics and tolerances.

| Fraction from top | Initial V | Final V | τ (µs) | Time to +2 V (ms) |
|---:|---:|---:|---:|---:|
| 0 | −9.35 | 3.57 | 131 | 0.277 |
| 0.25 | −8.15 | 3.11 | 151 | 0.350 |
| 0.50 | −6.95 | 2.65 | 160 | 0.431 |
| 0.75 | −5.75 | 2.19 | 158 | 0.587 |
| 1 | −4.56 | 1.74 | 146 | Never |

These are sensitivity points, not recommended adjustments. Do not add the individual RC scales as successive delays. The controller, supply and charge paths can overlap. A shorter inhibit can also leave residual charge. See [gate and crossing calculations](../c-lab/recovery_study.py).

## Replay of the original firmware

[999 phase results](rf-study/recovery.csv) · [Model](../c-lab/rf_path.py)

Each trial uses the recorded 0.5 ms pin samples, an 8 W request, the earlier 1.5 ms PA power tail and 5/3/1 ms operate/release/bounce assumptions. The new independent delay postpones gain after each bias release. A new inhibit restarts the interval. The delay is a step-response sensitivity parameter, not a solved circuit. Counts below use the inserted tuner and include the settlement sample. The shunt and meter columns are a separate calculation for the zero-delay 2K rows.

| Assumed gain delay | 2K at 14.060 | 2K at 7.140 | 2K at 7.160 | All builds at 7.140 |
|---|---:|---:|---:|---:|
| 0, 0.5, 1, 2, 4 or 5.5 ms | 1/6 | 5/6 | 0/6 | 25/37 |
| 6 ms | 1/6 | 0/6 | 0/6 | 20/37 |
| 8 or 10 ms | 0/6 | 0/6 | 0/6 | 20/37 |

For 08_06_26_A.pk1 the placement command was sampled at 256.5 ms and RF1 fell at 257 ms. Modeled K25 settles at 262.5 ms. A 5.5 ms delay lands exactly on the inclusive endpoint. A 6 ms delay clears it. This explains the apparent step in the table. It cannot identify the actual hardware delay. Other builds can expose contacts to input drive or residual output regardless of when amplification resumes. The 2K schematic cannot establish their analog timing.

## Shunt wiring and directional meters

[Four wiring scenarios](rf-study/shunt.csv) · [Shunt model](../c-lab/shunt_study.py)

Pages 3 and 9 show S10 (C_OUT_B) and S11 (C_IN_B) running separately from the ATU board to S21. Pages 11 and 12 show distinct coil drives. Page 35 shows two diode inputs feeding both shunt coils, but labels both C_OUT_B. The strongest working interpretation is **C_IN_B OR C_OUT_B**. Swapping the diode inputs would not affect that logic.

On p. 10, K24 and K25 each tie pin 5 back to common 4. With the modeled 4–3 rest position, energizing K24 removes the input connection, leaving capacitance at the output. Energizing K25 alone leaves capacitance at the input. With both released, both ends are tied by the common bus. With both asserted, the capacitor bus floats. This explains why a bit name can appear reversed in a matching calculation. Of 1,209 sampled change records on the six 2K builds, all 332 with both placement bits clear also had zero L and C codes. Both asserted was never sampled. These are event counts, not dwell times.

The separate RF contact problem persists. On p. 35 the literal 4–3 drawing leaves S1 disconnected. A different common assignment or harness would be required for direct bypass. No independent board photograph or alternate drawing established which one. The model compares paired OR with intended bypass, a 1 ms slower second relay, duplicate C_OUT control and the literal disconnected rest path. It keeps the two shunt relays distinct. Mismatched contact positions are modeled as open. It cannot resolve sub-sample break-before-make behavior.

For 08_06_26_A.pk1 at 7.140 MHz the paired interpretation kept the shunt inserted through the placement swap. Duplicate C_OUT control predicted 108.5 ms of direct routing with incident RF and 5.5 ms of live shunt movement. The paired model is more consistent with keeping the tuner available for both placements. Firmware behavior alone does not prove the wiring.

The two meters use a synthetic 75−j30 Ω load, ideal lossless matching and matched source. For first-meter forward power F1, R1 = F1 |Γin|². Conservation gives F2 = (F1−R1)/(1−|Γload|²), R2 = F2 |Γload|². Forward waves can exceed net delivered power. Direct bypass excludes meter 2. An unavailable antenna or open path reflects the full incident wave in this fixture. A real transient can involve multiple antennas, stored energy and partial contacts. This model does not solve those currents. The shunt CSV includes meter peaks and integrated reflected energy only for frequency and TUNE phases. Peaks can occur at different instants. The recovery CSV reports peaks during movement only.

## RF returning after a command

[111 replacement-pair trials](rf-study/travel.csv) · [Guard harness](../c-lab/guard_trials.py)

The original adverse test returned drive before the first command. The new radio initially honours mute, keeps acknowledgement asserted, then resumes 8 W relative to the first actual command. The monitor conservatively scores the input envelope at every moving group. It cannot establish watts at an individual contact.

| Return offset | Profiles with movement overlap | Fault | Further commands after return |
|---|---:|---:|---:|
| 1 ms | 37/37 | 37 | 0 |
| 3 ms | 37/37 | 37 | 0 |
| 7 ms | 0/37 | 37 | 0 |

The first monitored release lasted 4 ms. The six 2K profiles had two simultaneous commands, the other 31 one. The guard prevented subsequent commands. It could not undo a command already issued. A cooperative source or independent physical suppression is essential to covering this interval.

## Controlled low-power probes

[222 replacement trials](rf-study/pulse.csv) · [CPU1 search](../c-lab/scalar.c) · [Virtual source](../c-lab/pulse_trials.py)

The optional supervised source uses virtual mailbox 1016 (present flag and deciwatts) and 1020 (request). It is independent of both external PTT inputs. CPU1 checks for pre-existing drive, waits for settled contacts, requests the probe, checks 4–6 W in this fixture, allows eight warm-up ticks and takes the existing 60 samples. It withdraws the request and requires five consecutive quiet ticks before evaluating the result or issuing another relay command. A persistent tail times out. Cancellation drops the request and residual probe energy blocks ordinary routing. This is a simulator-only interface with no physical transmitter control or PA grant.

At 14.060 MHz all 37 profiles completed five nominal 5 W pulses (340 ms aggregate requested time) and committed one virtual match each. No energized tick overlapped unsettled contacts. Weak, excessive, missing, stuck-on and pre-existing drive each faulted on all 37 profiles without a saved revision. The test uses one load and a dedicated simulated source. It does not establish that a real exciter can start and stop this quickly or that the resulting match is optimal.

## Reproduce

Use the native lab setup, build both replacement processors and keep the repository root on PYTHONPATH. From c-lab the first two studies use the published traces without original images.

~~~sh
python recovery_study.py ../hardware/rf-study/rf-live.csv recovery.csv
python shunt_study.py ../hardware/rf-study/rf-live.csv shunt.csv
python simulator/guard_trials.py travel.csv travel
python pulse_trials.py pulse.csv
python -m unittest test_recovery
~~~

The decisive missing evidence is a synchronized record of RF1, TP11, local regulated bias, gate voltage and actual RF output, together with contact timing on the same board revision. No amplifier was connected for this study.
