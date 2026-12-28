# Why the amplifier can stay on the RF band after PTT release

The 37 paired PIC32 applications were run in Startup Lab with temporary EEPROM and independent CAT, counter and detector stimuli. This includes the 1K Taurus and excludes the original 1K-FA. All RAM changes mentioned below were confined to simulated processes. No firmware was patched. Do not reproduce an intentional frequency mismatch on a transmitting amplifier.

## Two separate decisions

1. During TX, can the RF counter select a different band? The answer depends on the CAT configuration and firmware. On four 2021 builds it also depends on the history of input 1.
2. After TX, will CAT reapply the selected route? CPU1 compares a new CAT row identifier with the previous CAT row identifier before comparing it with the active route. A flag set by counter processing can suppress this second check even after PTT release.

A valid report can therefore update the reported frequency without selecting the matching filter or ATU memory. The [earlier experiment](CAT-PRIORITY-37.md) established the behaviour. This trace identifies the relevant state and tests its effect.

## Mode matters

Input 1 began on 14.060 MHz. The counter reported 7.140 MHz for one second while keyed. The entries below give the selected band at the end of that interval. All trials used the same frequency conflict. ICOM sent broadcast frequency reports in both ICOM columns. The setting on the amplifier changed.

| Group | ICOM address disabled | ICOM address A4 hex | Kenwood active CAT |
|---|---|---|---|
| 19 builds without an address editor | 40 m | Unavailable | 40 m |
| Four 2021 builds below | 20 m | 20 m | 20 m |
| Other 14 address-capable builds | 40 m | 20 m | 20 m |

Disabled refers to the CI-V address setting. ICOM decoding remains active. The explicit-address test supplies matching broadcasts and does not simulate the whole polling dialogue. Kenwood uses FA reports. These results do not establish a priority rule for all radio dialects, inputs or bands.

For 08_06_26_A_V3.pk2 the counter code compares the candidate and active bands at CPU1 offset 0x1740C. The same-band path can proceed. The cross-band path tests the selected CAT type at 0x17414-0x17420 and, for ICOM, its configured address at 0x17428-0x17430. NONE or ICOM with address FF can proceed to the route update. Addressed ICOM and the tested active Kenwood mode bypass that update. The same distinction is present in 21_09_22_A_V3.pk2 around 0x17080-0x170A4. The older 13_05_21_A.pk3 path writes the new band at 0x15364 after a different set of checks.

## CPU1 trace on 08_06_26_A_V3.pk2

All code offsets are relative to the CPU1 application image. RAM locations are byte offsets. The labels describe observed roles, not manufacturer symbols.

| Location | Role |
|---|---|
| RAM 0x4E4 and 0x4EC | Input 1 incoming kHz and retained nonzero kHz |
| RAM 0x4B4 and 0x4BC | Input 2 equivalents |
| RAM 0x37C | Pointer to the last CAT lookup record |
| RAM 0x378 | Counter suppression flag |
| RAM 0x163C and 0x163E | Input 1 active band and row identifier |
| 0x19C3C-0x19C78 | Input 1 dispatcher retains nonzero reports and selects the active or inactive input handler |
| 0x170EC and 0x1B304 | Active CAT lookup by nominal frequency range |
| 0x17108-0x17124 | Compare 16-bit row identifiers, clear flag on mismatch, test flag and store pointer |
| 0x17164-0x17170 | Compare requested identifier with the active identifier only after the flag check |
| 0x172B0-0x172E8 | RF hold-window check using the separate RF record |
| 0x17584-0x17590 | Set flag and reload two counters to six |

Simplified control flow for a valid active CAT report after other guards pass follows.

~~~text
new = lookup_nominal_row(kHz)
if previous_CAT_row is absent or previous_CAT_row.id != new.id
    suppress = false
previous_CAT_row = new
if suppress
    return
if active.id != new.id
    request_route(new)
~~~

The RF handler has additional paths, including a comparison near the retained CAT frequency at 0x1726C-0x172AC. The flag is not a permanent lock. The timed holdoff and the flag are separate. The latter can remain set after the timed counters have expired. Other firmware paths can also clear it.

### Controlled replay

| Phase | CAT ID | Flag | Active ID | Selected band | ATU marker |
|---|---:|---:|---:|---|---:|
| Receive 14.060 MHz | 94 | 0 | 94 | 20 m | 74 |
| TX 7.140 MHz, CAT unchanged | 94 | 1 | 80 | 40 m | 60 |
| PTT released, repeat 14.060 MHz | 94 | 1 | 80 | 40 m | 60 |
| Report 14.099 MHz | 94 | 1 | 80 | 40 m | 60 |
| Report 14.100 MHz | 95 | 0 | 95 | 20 m | 75 |

The 14.060 and 14.099 reports point to 0x9D01EB50. The next record is at 0x9D01EB6C. The first record has nominal limits 14050-14099 kHz and RF hold limits 14040-14109 kHz. CAT changed rows at 14100 even though that value remains within the wider RF hold limits. This separates the post-TX effect from ordinary counter hysteresis.

The identifier compared at record offset +8 is 94, while the marked tuning slot is 74. The value at +2 is 74. Do not assume a fixed difference across the table. The 1K Taurus uses marker 94 here. The 2011 2K uses a different record layout and compares +2 directly. Its observed lookup selected the next row at 14100 despite the shared endpoint in the extracted ranges.

In the separate clear run, after releasing PTT and repeating the original CAT report for 1.6 seconds, the simulator set just the flag byte to zero and supplied 14061 kHz. All 33 displaced profiles returned to 20 m and the original marker. In the [previous unmodified run](CAT-PRIORITY-37.md), the same 14061 report did not restore the band. The other four profiles were already on 20 m. This is a causal test in volatile simulation state, not a suggested hardware intervention.

## The four 2021 builds

On a band mismatch with the tested CAT configuration, the counter path loads the retained frequency for input 1 from a fixed location. A nonzero value skips the normal update. The load does not select a different retained word when input 2 is active. Same-band changes can pass an earlier comparison.

| Image | Input 1 retained RAM | Load / branch offsets |
|---|---|---|
| 09_11_21_B_V3.pk2 | 0x4CC | 0x16E28 / 0x16E2C |
| 09_11_21_C_V3.pk2 | 0x4D0 | 0x16E28 / 0x16E2C |
| 28_09_21_A_V3.pk3 | 0x4B8 | 0x16AEC / 0x16AF0 |
| 18_10_21_B_V3.pk3 | 0x4C0 | 0x16B50 / 0x16B54 |

Both inputs were configured for ICOM with CI-V address disabled. The selected input always began at 14.060 MHz and saw 7.140 MHz RF.

| Control | All four 2021 builds | June 2026 1.3K reference |
|---|---|---|
| Input 1 with retained report | 20 m | 40 m |
| Input 1 with only its retained word cleared in virtual RAM after keying | 40 m | 40 m |
| Input 2 with no input 1 history | 40 m | 40 m |
| Input 2 with input 1 reporting 14.160 MHz | 20 m | 40 m |
| Input 2 after a single earlier 14.160 MHz input 1 report, then input 1 silent | 20 m | 40 m |

The last two cases distinguish live traffic from retained state. In the silent case input 2 still reported 14060, while input 1 retained 14160. No user action on input 2 changed the tested initial conditions between the cold and previously used cases. This looks like a fixed-input selection error. Manufacturer intent is unknown. The reference comparison covers this mode only.

## Implications for monitoring

Verify the amplifier's selected band independently of the radio frequency before transmitting. A current CAT value or a successful poll is insufficient evidence of relay selection. A changed band alone also cannot identify the active ATU row. A replacement controller should track requested and applied routes separately and reconcile them after RF and PTT have cleared. This study does not implement or validate a hardware recovery procedure.

## Replacement simulator frequency allowance

The Unified panel compares the selected input's CAT report with the quantized counter reading. Set **CAT / counter tolerance** under replacement settings and save in idle standby. The default is 4 kHz inclusive. The setting accepts whole values from 0 through 10 and stays outside stock EEPROM. This is a diagnostic policy. It does not relax the checks on the routed frequency during tuning or change switching, TX permission, ATU windows or the stock firmware.

The June 2026 1.3K comparison at 0x1726C through 0x17288 uses strict inequalities against retained CAT plus and minus 5 kHz. Its nearby-frequency path also checks a record pointer. This is evidence for the choice of default, not a universal specification for measurement accuracy. The replacement uses the actual simulated counter reading, with steps of 1 kHz on six profiles and 2 kHz on 31.

Under **Simulated inputs**, select CAT1 or CAT2 on the active side. Set Frequency to 14099 and Counter with CAT to 14100. The readings agree within tolerance despite crossing a nominal ATU boundary. A difference of 5 kHz in the same band reports a frequency mismatch at the default setting. Different bands and out-of-band readings have separate indications. A missing source shows waiting. CAT input here is a single report and expires unless refreshed.

Run `python check_tolerance.py results/tolerance.csv` after building the replacement pair. The checks include both signs, missing inputs, cross-band and out-of-band cases, and a changed setting after reopening.

## Frequency counter calibration

In the Unified panel, open **Replacement settings** and find **Frequency counter calibration**. Start with a known reference frequency. Compare the raw count to that reference and preview an integer trim from -20 through +20. Positive trim raises the reading. Each step is approximately 55.6 ppm. Choose **Save preferences** in idle standby to apply it to subsequent gates. **Reset to zero** and **Copy EEPROM value** both stage a value for saving. The workspace defaults to zero and remembers the saved setting across restarts.

The [stock calibration study](../docs/CALIBRATION.md) identifies a signed timer byte at 0x80D9. An erased byte (0xFF) also decodes as a legal -1, so the displayed value alone cannot establish factory calibration. Copy only if its provenance is known. The simulator never writes this preference to stock EEPROM.

Replacement CPU1 computes `round(raw_kHz * (18000 + trim) / 18000)` after the gate closes. At 14100 kHz, +1 gives 14101 kHz and -10 gives 14092 kHz. This digital correction leaves the simulated timebase, UART and original 1 or 2 kHz acquisition resolution unchanged. The corrected value feeds CAT comparison and, when the counter is selected, band and ATU selection. Check near boundaries. CAT itself stays unchanged. Keep the separate tolerance for residual error.

Run `python check_trim.py results/trim.csv` to sweep all 41 values on each of 37 profiles at 14100 kHz, reject invalid preferences, reopen with -10, check CAT disagreement and fallback, and verify the stock EEPROM snapshot remains unchanged.

### Automatic calibration from CAT

This is an opt-in Startup Lab estimator for the replacement pair. Use a stable simulated carrier whose actual TX frequency is accurately represented by CAT in whole kHz. Split operation, offsets, modulated signals, coarse band codes and a radio reporting its receive VFO can invalidate the reference. This procedure measures agreement with the radio. It cannot determine the radio's absolute accuracy.

1. Open **Replacement settings and virtual exciter**, then **Frequency counter calibration**. In idle standby choose **Start new collection**. This clears prior observations and locks collection to the selected input.
2. Under **Simulated inputs**, use the matching CAT source and select CW in **Virtual CAT mode**. For this first example select **Exact timer steps**. Enter CAT in **Frequency** and the independent uncorrected reading in **Counter with CAT**, both in kHz. The virtual gate works with detector power at zero. Check PTT and click **Set virtual inputs**. Wait for five stable gates. Uncheck PTT and click **Set virtual inputs** again.
3. Repeat for at least four transmissions, covering at least three references separated by 1000 kHz or more. For a +8 step example use CAT/raw pairs 7100/7096, 14100/14093, 28500/28487 and 50100/50077. The 2 kHz profile floors odd inputs to the next lower even value.
4. Review the suggested absolute trim. **Use suggested trim** stages it. **Save preferences** in writable idle standby applies it. **Clear observations** discards the session without undoing a saved trim. Sessions also end on simulator reset. Only the preference persists.

Replacement CPU2 sends the frequency in the low 17 bits of SPI types 5 and 6. Bits 17 through 19 indicate a fresh frequency, eligible mode and disqualifying mode respectively during this keyed interval. They reset on unkey or reconfiguration. These are private replacement extensions. Rebuild both processors together. The virtual radio can send ICOM CI-V 01/04 or Kenwood MD mode reports. The decoder accepts CW, reverse CW, FM, RTTY and reverse RTTY codes. Other radios without a recognized mode report cannot calibrate. Use only stable signals with the carrier at the reported frequency. Mode alone cannot guarantee carrier alignment, especially with CW pitch, FSK shift, split or multiple radios on one bus.

CPU1 runs the integer estimator in foreground code in `counter_fit.c`. Python models the counter and displays CPU1 results. Each PTT interval requires fresh frequency and mode evidence on the selected input. CPU1 captures a same-band window within 500 ms of qualifying the reference, then keeps watching for changes through release. One PTT cycle contributes at most one observation, up to 64 per session. An input change, fault, protection signal, shutdown or tuning stops collection.

For each exact observation CPU1 retains integer trims t from -20 through +20 satisfying

~~~text
raw * (18000 + t) <= CAT * 18000 < (raw + gate_step) * (18000 + t)
~~~

This uses the simulator's floor quantization and assumes a single constant integer trim. There is no averaging of repeated cache frames. A sample with no feasible trim is rejected. Otherwise all accepted samples must agree on one value. If several remain, try a higher frequency. If none remain, check the reference and restart. For example, at 2 kHz resolution exact raw/CAT matches at 7100, 14100, 21200 and 28500 permit both -1 and 0. A matching 50100 resolves that ambiguity. Noise or fractional clock error may prevent a unique fit. The separate CAT diagnostic tolerance does not widen the fit.

After rebuilding both guests, run `python check_counter_fit.py results/auto-trim.csv`. The 37 replacement profiles exercise simulated ICOM CAT1 frames, SPI, PTT, counter gates, injected trims 0, -10 and +8, rejection cases, preference persistence and EEPROM preservation. These are simulator tests with synthesized offsets, not measurements of stock hardware.

### Statistical correction and oscillator simulation

1. In idle standby select **Statistical (ppm)**, set the simulated oscillator properties and start a new collection. A positive offset makes the counter read high. The simulator adds a linear temperature term relative to 25 C and independent Gaussian jitter at each gate. It carries fractional edge phase between gates and randomizes the initial phase on a frequency or key change. The temperature input is a proxy from ADC5. These parameters are experimental and have not been measured on a physical amplifier.
2. In Simulated inputs set CAT and counter to the **same** frequency. Cycle through 14100, 21200, 28500 and 50100 kHz, with fresh mode and CAT reports as above. Wait for **eight gates** before releasing PTT. Repeat for 12 or more transmissions. Try 24 transmissions with temperature increasing from 25 to 48 C in 1 C steps. Clear observations to stop collection. The simulated clock continues to run until exact collection or reset.
3. Review the estimated correction and approximate interval. Use the suggestion and save in writable idle standby. **Fine correction** accepts integer ppm from -1111 through +1111 and overrides the timer setting. Clear that field to return to whole steps. The suggestion is absolute. Existing correction is excluded from the fit. No setting is automatically written.

CPU1 averages eight raw gates per burst and rounds the relative difference from CAT to integer ppm. Each burst gets one vote. At 12 or more observations with three or more separated frequencies, CPU1 uses the sample scatter across bursts to estimate the standard error. The interval half-width uses a conservative 2.21 multiplier, upward integer rounding and a 2 ppm floor. CPU1 withholds the suggestion if this half-width exceeds 18 ppm or if the interval includes zero. This is an approximate 95% interval for a mean under independent, representative errors. Systematic reference errors and correlated temperature drift can invalidate coverage. It is neither a guaranteed error bound nor a prediction of the next gate. No temperature curve is installed.

A 1 ppm setting gives finer control than the 55.56 ppm timer step. CPU1 rounds the corrected reading to whole kHz. A single raw count still represents 1 or 2 kHz. The estimated correction can therefore improve without changing a particular displayed reading.

### Replacement guest regression results

Run the following after rebuilding the pair. Each command exercises 37 simulated profiles.

~~~text
python check_drift.py results/cpu1-drift.csv
python check_fit_controls.py results/cpu1-controls.csv
python check_counter_fit.py results/cpu1-exact.csv
python check_trim.py results/guest-trim.csv
python check_tolerance.py results/guest-tolerance.csv
~~~

The ICOM CAT1 drift trial used alternating initial errors of +32 and -32 ppm by profile, +0.2 ppm/C, a 25 to 48 C ramp and 2 ppm RMS jitter with seeds 3700 through 3736. Each trial included 24 accepted CW, FM and RTTY reports and five rejected missing or unsuitable mode reports. The comparison target was the negative of the average injected clock error, either -34.3 or +29.7 ppm. All 37 intervals included that target in this run. This does not establish general coverage.

| Counter step | Profiles | Mean absolute correction error | Maximum |
|---|---:|---:|---:|
| 1 kHz | 6 | 0.57 ppm | 0.7 ppm |
| 2 kHz | 31 | 0.87 ppm | 2.7 ppm |
| Combined | 37 | 0.82 ppm | 2.7 ppm |

For these targets the closest possible whole timer step would miss by 23.49 ppm on average. This comparison concerns correction coefficients only. Reopening each workspace checked the saved correction at 50100 kHz and verified the unchanged EEPROM snapshot. The Kenwood CAT1 controls withheld corrections on all 37 profiles both at zero error and with alternating +120 and -120 ppm offsets. No physical equipment was used.

## Reproduction and evidence

From tools/startup-lab/c-lab with the existing lab dependencies, a private image library and an empty results folder, run with Python assertions enabled.

~~~text
python cache_trace.py LIB results/edges.csv boundary
python cache_trace.py LIB results/clear.csv clear
python cache_trace.py LIB results/modes.csv address kenwood
python cache_inputs.py LIB results/inputs.csv
python cache_report.py results
~~~

matrix.csv gives one row per build. The raw files include CPU1 RAM, flash pointers, branch locations and expander markers. Transitions list elapsed milliseconds followed by flag, band, active identifier and marker. Band indices 4 and 2 represent 20 and 40 m. Markers are synthetic L values written only to disposable EEPROM. They represent the commanded network and cannot establish mechanical relay timing. The script locates the CAT comparison in each image by instruction pattern. The four exception branch offsets above were checked separately against disassembly. No real amplifier or radio is required.
