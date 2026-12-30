# How long must RA14 or RA15 remain low?

[Repeated overdrive, bias recovery, IC5 and timed peripheral tests](DRIVE-BURSTS.md)

[38-profile RA14 to RF1 traces, analog bias path and peripheral trials](DRIVE-RESPONSE.md)

**The earlier 40 ms drive trip ended before any of the 37 original applications had qualified an overdrive fault.** CPU1 observed the input. It started a timer, then took the recovery path when the pin returned high. In the extended test, holding RA14 low raised RF1 in all 37 builds.

[Per-build timing and conditions](reset-study/pin-gates.csv) · [333 stock trials](reset-study/protection-windows.csv) · [Controller pin reference](CONTROL.md) · [Previous short test](../c-lab/COMBINED.md)

These are measured application outputs on simulated boards. RF1 high is an inhibit request. It does not measure PA bias, incoming RF, an analog comparator's independent effects or the instant a relay contact opens. **Do not inject these faults on equipment or use the measured delays as permissible exposure times.** The 37 packages include the Taurus generation, not the original 1K-FA.

## A worked example

For 08_06_26_A_V3.pk2 the CPU1 application reads PORTA bit 14 at offsets +30E8, +3128, +314C and +3164. The corresponding bit 15 sites are +3208, +324C, +3274 and +328C. The four checks cover initial assertion, continued assertion, the end of the recovery interval and reassertion during recovery. These paths poll the pins. The AUTO replacement uses edge interrupts.

| Time after asserting RA14 | Held low | Released after 40 ms |
|---|---|---|
| 1 ms | Timer loaded with 100 | Same |
| 40 ms | 61 ticks remain | Same |
| 41 ms | Countdown continues | Recovery timer loaded with 10 |
| 101 ms | Fault bit 1 set in RAM word 0x3EC, RD6 low | No overdrive fault |
| 110 ms | RF1 high | RF1 stays low during observation |

For this build the drive state starts at RAM 0x23E and SWR at 0x244. The recovery and qualification halfwords are at offsets +2 and +4 within each record. The SWR path sets bit 0. The drive and SWR events are 0x16 and 0x15 respectively. The warning, transfer command and RF1 change need not happen in the same tick. RAM locations vary by build.

## Drive protection on RA14

| Observed active timer | Clear timer | Builds |
|---:|---:|---|
| 80 ms | 2 ms | 5 |
| 80 ms | 40 ms | 2 |
| 100 ms | 10 ms | 22 |
| 1,000 ms | 500 ms | 8 |

The 1,000 ms group comprises all six 2K builds plus 14_10_15_A_15s.pk2 and 31_07_18_C_15s.pk2. The 80 ms group comprises 30_09_20_D and 02_12_20_C on both pk2 and pk3, plus 29_07_19_A, 17_04_20_A and 17_04_20_E on pk3. The table describes the selected startup path. Other selector branches exist in the [earlier calibration study](../evidence/history-guards.csv).

None of the 40 ms RA14 pulses set the fault or raised RF1. Sustained RA14 produced a fault after 80.5–1,001 ms and RF1 high after 92–1,002 ms. Adding detector counts also gave 37 trips. The May 2011 2K application raised RF1 without a sampled RD6 drop in this window. Keep these two outputs separate when interpreting traces.

## SWR protection on RA15

[The disassembly check](../c-lab/pin_gates.py) follows the initial bit test to the qualification timer store. In the CSV, hexadecimal operands are unsigned RAM halfwords and decimal operands are comparison constants. They are internal quantities, not calibrated watts or raw ADC thresholds.

| Additional conditions before loading the timer | Builds |
|---|---:|
| No extra detector comparison in this branch | 14 |
| One internal quantity at least as large as another, no absolute minimum | 1 |
| Relative comparison and a minimum of 11 | 4 |
| Relative comparison and a minimum of 51 | 10 |
| One minimum of 51 | 6 |
| Two minima of 51 and 101 | 2 |

The relative comparison alone on 29_07_19_A.pk3 also passed at idle detector levels. This explains why 15 builds responded to the pin alone even though only 14 omit a further comparison.

| Stimulus while keyed | RF1 high within the test |
|---|---:|
| RA15 low for 40 ms at baseline | 1/37 |
| Sustained RA15 at baseline | 15/37 |
| AN0–3 set to 350, 8, 350, 0 with RA15 high | 0/37 |
| Same readings with RA15 low | 35/37 |
| AN0–3 set to 350, 160, 350, 0 with RA15 high | 0/37 |
| Same higher reverse reading with RA15 low | 37/37 |

The 2015 and 2018 pk2 builds required the stronger stimulus in this comparison. The separate [PORT study](PORTS.md) used a different starting fixture and reported other reverse-only outcomes. These trials hold the selected phase and initial conditions fixed. They do not establish a universal truth table for SWR.

The exceptional **21_09_22_A_V3.pk2** loaded a 20 ms SWR timer, set the fault at 21 ms and raised RF1 at 30 ms. Across combined trials the measured counts were 20 ms on one build, 50 on seven, 100 on 21 and 1,000 on eight. Detector qualification may add time before the countdown even begins. The latest RF1 response was 1,163.5 ms.

## Test method

[Stock driver](../c-lab/stock_protection.py) verifies package hashes, starts both original processors, requests OPERATE and holds PTT1. Each scenario returns to the same keyed checkpoint with RF1 low and both fault bits clear. The test checks the external PORTA stimulus at each half-millisecond step and observes guest RAM and latches without forcing timer expiry. PTT remains asserted when the 40 ms pulse ends, isolating recovery from unkeying. Sustained observations last up to 1,800 ms, ending early after the recorded transitions. Blank CSV fields mean no observation in the window.

## Changes in the replacement pair

### PTT timing

CPU2 prioritizes a changed PTT owner in the normal report schedule, with an independent sequence number and a minimum six foreground steps between extra reports. Restart replies retain precedence. Each of 37 profiles underwent ten silent key/unkey cycles at different schedule phases. Times start at the request. The [before](reset-study/ptt-before.csv) and [after](reset-study/ptt-after.csv) measurements use the same [driver](../c-lab/key_phase.py).

| Output | Previous | Revised |
|---|---:|---:|
| K_OUT command | 1–5.5 ms | 1–1.5 ms |
| Exciter release, mean | 35.14 ms | 33.75 ms |
| Exciter release, range | 33.5–38 ms | 33.5–34.5 ms |
| Exciter mute after unkey | 0.5 ms | 0.5 ms |

The two 14 ms transfer waits and 4 ms bias guard remain in place. Millisecond rounding and peer communication affect observations. Original applications release earlier in the [short comparison](../c-lab/COMBINED.md). No data here establish that shortening mechanical guards is safe.

### Routing

[196 mode tests](reset-study/antenna-modes.csv) use two simulated CI-V sources at 14.060 and 7.140 MHz. The replacement SPI format reserves nibble 8 for an inactive radio. A single eligible antenna now works without inventing an antenna assignment for the unused input. [Single and swapped tests](reset-study/route-pair.csv) cover every profile.

SO2R looks up the other radio's selected slot using its reported frequency. A missing or conflicting assignment prevents release. All 32 distinct assignments released input 1 and all 32 shared assignments withheld permission. All 196 overlapping PTT cases finished with both inhibited. The matrix also covers 32 REMOTE ANT5 cases, 32 COMBINER selections, 31 bank B selections and 37 RX-only exclusions. Five fixed-mode profiles skip the three selectable modes. The [both-input regression](reset-study/irqloop.csv) exercises both PTT paths.

This is an exclusion policy. It does not reproduce every stock handover, control a second physical amplifier in COMBINER, establish RX relay wiring or prove the freshness of a radio's last reported frequency. Never treat a parked input as a second usable port.

### Other paired scenarios

[888 checkpoints](reset-study/paired-scenarios.csv) cover both original and AUTO applications. An 80 ms interruption of SPI during transmission left RF1 low on all original applications. AUTO raised it and recorded link loss on every profile. With AN5 at 320 for 1.2 s the same 26 builds on each path showed RF1 high. The remaining 11 were low at that checkpoint. An endpoint alone says nothing about shorter excursions or analog inhibition.

All AUTO profiles accepted the 7.140 → 14.060 → 7.140 MHz FA sequence and changed then restored expander words. The original paths showed that change on 35 builds. No change was seen at the sampled endpoints on 14_10_15_A_15s.pk2 or 17_05_11_A.pk1. The experiment used 180 ms per frequency and a synthetic 7 MHz ATU fixture. It cannot distinguish a slower response from an unsupported frame.

The Elecraft fixture issued no PC query in either path. The unsolicited PC073 reply produced no observed set command. AUTO also left the automatic search inactive in its read-only session. These negative results are separate from the following [positive controls](reset-study/active-bench.csv).

* The original ATU enable interval was 222–2,621 ms at 7.140 MHz with a simulated 50 Ω load and 10 W drive. WATCH completed its simulated search after 569 ms from return of the key helper. The start markers and detector models differ. These are activity checks, not a speed ratio or proof of a successful match.
* The original CPU2 parser and formatter restored all 101 tested PC values on input 1 for each package in isolated replay. With explicit power management and FLEX-RADIO selected, the supervised WATCH pair queried, applied a setting, then restored PC073 on all 37 profiles. This does not prove end-to-end AUTO power control.

### Startup

AUTO now preloads both CPU2 inhibit latches before clearing SRAM. Both guests check the reset cause, request and verify the simulated peripheral bus divider and enable the watchdog from guest code. [296 entry probes](reset-study/boot-contract.csv) check 74 normal starts and 222 negative controls covering a lost divider write, ignored watchdog enable and brownout indication. All negative controls latched INVALID with inhibit requested. [Independent watchdog tests](reset-study/watchdog-pair.csv) retain communication recovery and repeated-failure lockout.

The simulator supplies the initial oscillator, watchdog period, reset jump and retention behaviour. There is no verified physical oscillator startup, configuration-word image, protected-register unlock sequence for real silicon, vendor bootloader or hardware recovery guarantee. No installation package was built.

## Reproduce

Use the [C lab environment](../c-lab/NATIVE.md#reproduce-the-tests) with assertions enabled, the AUTO, WATCH and strict peer builds, native stock backend and the private library directory in $fw. Run in c-lab. The before file was measured at dd142e9.

~~~powershell
$env:SPE_FAST = "native"
python stock_protection.py $fw build/protection-windows.csv
python pin_gates.py $fw build/protection-windows.csv build/pin-gates.csv
python key_phase.py build/ptt-after.csv
python route_matrix.py build/antenna-modes.csv
python joint_trials.py build/route-pair.csv routing
python joint_trials.py build/watchdog-pair.csv reset
python autonomous.py build/irqloop.csv
python boot_contract.py build/boot-contract.csv
python paired_scenarios.py $fw build/paired-scenarios.csv
python active_bench.py $fw build/active-bench.csv
~~~
