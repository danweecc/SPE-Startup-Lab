# Autonomous tuning and radio control in Startup Lab

[Newer experiments with the AUTO ATU panel, complete TR0003 comparison, verified CAT return and a fresh mute interlock](TR0003.md). The timing and command-only restoration results below describe the earlier baseline.

**Simulator only.** These experiments execute the replacement CPU1 and CPU2 applications against 37 catalog profiles. They use temporary EEPROMs, virtual contacts and UART queues. Only the transfer timing comparison uses recordings of original applications. No amplifier, bootloader, serial device or vendor firmware upload is involved. The test source, detector scaling, relay timing and journal space have no approval for hardware use.

## How a tuning cycle works

1. In the [AUTO pair](autonomous.py), enable the disposable journal and attach the [probe fixture](auto_probe.py). The default pair is write-protected. The existing read-only graphical session does not attach a probe.
2. Send key 9 in settled standby. CPU1 requires a valid route, both radios inhibited, no drive, no transfer in progress and a writable test image. It locks the frequency, input, antenna, bank and memory slot.
3. [CPU1](scalar.c) requests a pulse through a **virtual latch tap** on LATA bit 13. No output driver is enabled for it. This is an emulator convention, with no inferred amplifier net. Both transmitters stay inhibited and RF1 stays high. An external synthetic source supplies 5 W in the model.
4. The fixture reads the expander words and advances the [contact model](../simulator/relay_bank.py) with 5 ms operate, 3 ms release and 1 ms bounce. Its actual L, C and capacitor position determine the impedance seen by the bridge. It never reads the candidate, best score or desired relay state from guest RAM. CPU1 has no position feedback. The overlap check is an external observation of modeled contact motion.
5. The ADC scan supplies forward and reverse amplitude on AN0/AN1 and antenna forward and reverse on AN2/AN3. AN4 remains an independent drive input. The [supervisor](supervisor.h) allows mismatched probe readings only inside a bounded, muted measurement or decay window. Ordinary operating thresholds still apply outside that window. Independent comparators remain live. The fixture uses 50 counts per square root watt and a 1.11 antenna reverse correction.
6. CPU1 evaluates the existing match, tries known reactance steps, estimates the load, searches candidate matches, checks the winner and requests quiet before changing relays. A close preflight match skips the write. The existing limits are 40 evaluated probes and 20 seconds. A missing source times out. Frequency changes, PTT, drive or cancellation stop the search.
7. The [memory lookup](tune_memory.c) and [transaction code](transfer.c) independently resolve the three-byte record. All three addresses must agree. Only the masked record enters the existing page journal. Search result 2 means queued. Confirm that the generation advances before reporting a successful save. The laboratory reservation at 0xC000–0xE8FF is synthetic.

## Results at 14.050 MHz

The fixed example uses 82.8145 + j27.4115 Ω, initially 1.9209 SWR. Each profile ran the same two deterministic experiments. L and C are relay codes. The final SWR is computed from the settled simulated network.

| Fixture | Profiles | Pulses | L | C | C_IN | Final SWR | Key to commit |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Ideal network, quantized detectors](../hardware/reset-study/auto-probe.csv) | 37 | 11 | 10 | 62 | 1 | 1.036 | 1,092 ms |
| [Lossy network and noisy input bridge](../hardware/reset-study/auto-noisy.csv) | 37 | 5 | 10 | 61 | 1 | 1.033 | 526 ms |

The second case uses seed 701, 3% component tolerances, finite Q, contact and stray effects, nominal detector noise and amplitude ripple. The output bridge stays quantized. Several variables changed together. This is one load and one noise sequence, so these times cannot predict general performance.

No pulse overlapped modeled relay motion. The record began at 0x104DE in 35 profiles, 0x104DB in 17_05_11_A.pk1 and 0x1051A in 08_06_26_A_T.pk5. Each run restarted from two interrupted snapshots, after arming the journal and after programming the target page. All 148 recovered the old data outside the journal. All 74 committed restarts recalled the new contacts and skipped a redundant write. Cuts inside a page program remain untested here.

[259 interruption trials](../hardware/reset-study/auto-abort.csv) injected one event during the first pulse at 7.100 MHz into 65 + j15 Ω. Every EEPROM remained byte-identical. Maximum time to observe request withdrawal was 1 ms for cancellation, drive or comparator assertion, 1.5 ms for PTT, loss or excessive probe power, and 6.5 ms for a change to 7.190 MHz. These are 0.5 ms samples of a logic signal. RF extinction and contact motion require separate measurements.

## Exciter power and routing

[166 radio cases](../hardware/reset-study/auto-radio.csv) used opt-in CAT power control. CPU1 sends permission, target and mode over SPI. CPU2 parses the original setting, holds it during override and emits the original value on standby. FLEX ran on both inputs in every profile. Kenwood and Yaesu FT991/FTDX ran on input 1 in every profile. The 18 profiles with the tested CI-V address editor also ran Icom at 0x64. Icom uses raw 0–255 values. The other fixtures use PC commands. The 2018 1.3K profile requested 2, below the Kenwood and Yaesu minimum of 5, so both changes were withheld. A delayed first reply forced a retry on all non-FLEX fixtures. The tests observe outgoing commands. A disconnected radio can miss a restoration and requires independent readback.

[Dynamic SO2R](../hardware/reset-study/auto-dynamic.csv) exercises 32 selectable profiles. Input changes pass through both selectors disabled, then settle on the requested receive input. Retuning the inactive radio onto the same antenna invalidates the pair. Expiring its CAT report also blocks the pair. Fresh, distinct reports allow input 1 again. Overlapping PTT locks both radios until both release. Losing both frequencies clears both route nibbles. The [mode matrix](../hardware/reset-study/antenna-modes.csv) covers COMBINER, remote antennas, RX-only exclusions and banks. Five fixed-mode builds lack selectable SO2R. This is logical routing and input selector coverage. Physical auxiliary RX paths and external combiner behavior remain unverified.

## Transfer contact timing and cold power

[Replay of the existing pin traces](../hardware/reset-study/transfer-windows.csv) gives times from PTT1 at 0.5 ms resolution. In 32 original profiles K_OUT and KIN were first observed in the same sample. Five staggered them by 2 ms. RF1 fell 1.5–6 ms after KIN. In 33 profiles input 1 release followed PTT by 3.5–12.5 ms. Four 2020 builds kept the mask at 3 throughout the 100 ms recording. Blank cells mean no observed release. With an illustrative 6 ms contact interval, 16 of 33 observed releases precede the modeled settling deadline. A negative margin indicates possible overlap only. The recordings cannot establish contact position or actual RF.

AUTO commanded K_OUT at 1 ms, KIN at 15 ms, RF1 low at 29 ms and input release at 34 ms. The conservative guards remain in place. The replay uses the previously captured [original](../hardware/reset-study/original-io.csv) and [AUTO](../hardware/reset-study/auto-io.csv) traces.

[Cold cycles](../hardware/reset-study/auto-cold.csv) hold both processors in common reset until the synthetic logic rail reaches 3 V and clock qualification lasts eight half-millisecond ticks. The harness creates fresh cores at release, with external pins, sensors and EEPROM attached before guest execution. The guests execute synthetic reset vectors and configure clocks, watchdogs, ADC and SPI. Ready took 80.5–83.5 ms after restoring the clock with the rail up, and 90–93 ms from a discharged rail. The oscillator, voltage ramp and common release are assumptions. There is no simulation of the vendor loader, independent reset skew or brownout during programming.

## Reproduce

Run in c-lab with the [normal build prerequisites](NATIVE.md) and assertions enabled. The CSV outputs are disposable.

~~~powershell
$env:PYTHONPATH = "../simulator;../experiments;.tools;."
$env:SPE_FAST = "native"
python -c "from build import build; build(watch=True,autonomous=True); build(watch=True,autonomous=True,page_test=True)"
python -m unittest test_auto_probe
python auto_probe.py build/auto-probe.csv
python auto_probe.py build/auto-noisy.csv --noisy
python auto_abort.py build/auto-abort.csv
python auto_radio.py build/auto-radio.csv
python route_matrix.py build/auto-dynamic.csv --dynamic
python route_matrix.py build/antenna-modes.csv
python transfer_windows.py build/transfer-windows.csv
python auto_cold.py build/auto-cold.csv
~~~
