# Dual PIC32 C lab

[Normal operation and restart tests against 37 stock profiles](../hardware/auto-normal/README.md)

[AUTO protection, comparator counters and controlled return to Standby](../hardware/BIAS-LOOP.md)

[RAM layout, cycle estimates, tuning stability and keyed fault tests](RAM-TIMING.md)

[Clock drift, SPI reply scheduling, pin comparison and reset tests](PHASE-STUDY.md)

[Independent 8 MHz clocks, PLL startup, timed UART and SPI experiments](CLOCKS.md)

[Peripheral startup comparison, clock, interrupts and GPIO](PERIPHERAL-INIT.md) · [Pin coverage by CPU](../hardware/init-study/pins.csv)

[Run AUTO Full and inspect the 37-profile integration results](INTEGRATION.md)

[WATCH and AUTO qualification across 37 profiles](QUALIFICATION.md) · [Run the complete simulator suite](qualify.py)

[Counter stability, ATU boundary recall and CAT restart recovery](STABILITY.md)

[Development walkthrough and screenshots](../docs/DEVELOPMENT.md) · [Run the unified pair](UNIFIED.md) · [Two-radio interlock](SAFETY-LINK.md)

[TX inhibit across 37 builds, CAT cables and the replacement SPI handshake](../hardware/TX-INHIBIT.md)

[PA supervision, STANDBY discharge and voltage telemetry across 37 builds](../hardware/RAIL-SUPERVISION.md)

[USB DTR/RTS, wake sources and PA supply control across 37 builds](../hardware/SUPPLY.md)

[RF0, supply control, protection and thermal decisions](../hardware/INTERLOCKS.md) · [Original versus replacement I/O](../hardware/io-gaps.csv)

[Hardware-assisted LCD renderer and 37-profile results](TILE-PANEL-37.md) covers the 240 x 64 display, PMP service, page changes and alarm latency.

[CPU1 CAT cache and input history](CAT-CACHE-37.md) explains the post-TX routing latch, the four 2021 builds and how CI-V addressing changes interband behaviour.

[CAT versus counter priority and original CPU2 power reception](CAT-PRIORITY-37.md) covers the four 2021 exceptions, post-TX route retention, replacement radio profiles, coupled drive tests, protection observations and the graphical editor.

[CAT exciter management and the LCD browser](EXCITER-37.md) explains the virtual FLEX-RADIO responder, per-band overrides, settings persistence, simulated ALC feedback and the 37-build comparisons.

[Persistent internal U3 simulation, compatible stock export, CAT power table and LCD inversion](REVERSIBLE-37.md) covers the current opt-in experiments. Read the stock shutdown warning before interpreting rollback comparisons.

## Return to the original simulator EEPROM

Keep an independent full backup before any experiment. Close the simulator and run
`python stock_copy.py lab.sqlite stock.sqlite` with a new destination. The command
verifies the original generation and current build and identity, refuses pending
journal pages, copies all 256 KiB of the virtual image and verifies readback.
The source retains your edits. The copy discards every change since workspace
creation, including later CAT and ATU saves. Generation zero is only as accurate
as the supplied baseline. A synthetic workspace cannot recover an amplifier.

Keep journal storage separate. Any future in-device journal must preserve the
original contents of its own pages too, including unused and unknown bytes.
An erased marker or successful transaction alone does not restore those bytes.
Require a verified independent pre-change image and a recovery route that works
without the replacement application before considering hardware.

Run `python check_stock.py PRIVATE_LIBRARY standby.csv` to exercise CAT and ATU
changes and boot the original pair against the stock copy and untouched control.
Append `--defaults` to retain the default startup setting instead of requesting
standby in the synthetic fixture. Compare the LCD, both EEPROM operation counts
and the full image after boot. This does not test flashing or bootloader access.


[U2 and U3 access study, two-page recovery, detector replay and panel examples](INSIDE-37.md) covers 37 PIC32 packages.

[Compare the original and replacement processor pairs](REPLAY.md) and explore CAT memory boundaries, switching delays, virtual PA feedback and fault tests.

[Run the unified replacement firmware](UNIFIED.md) with CAT, SET, automatic ATU recall, tuning, interlocks and the SPE-dash LAB connection across 37 simulator profiles.

[Run both replacement PIC32s without an SPE package](../docs/REPLACEMENT-PAIR.md) and try CAT, live measurements and standby switching across all 31 profiles.

[SET dependencies, LAB2 connection and full EEPROM recovery](../docs/SET-AND-RECOVERY.md) cover the 31 production builds in the development branch.

[Development experiments with the C tuner, distributed RF tests and receive-only CPU1](../docs/C-ATU.md) · [Dashboard speed comparison](../docs/DASHBOARD-TIMING.md)

[Dashboard connection check](../docs/DASH-CHECK.md) · [Timing comparison](comparison.csv) · [Reference experiment](../docs/TIMER-SWITCHING.md)

This is an offline development target for Startup Lab. Both programs are original, freestanding little-endian MIPS32r2 code. No SPE image is needed. Only the software model supplies their startup contract, synthetic registers and interrupt context. These programs are incomplete and unsuitable for an amplifier. Do not program them onto a board. Nothing here opens a COM device, creates an SPE update package or tests a real bootloader.

## Persistent CPU1 settings

[Open the CAT and SET editor](../docs/PERSISTENT-SETTINGS.md) after installing the dependencies below. Run `python settings.py init station.sqlite 7` once and then `python settings.py gui station.sqlite`. The watcher now reads saved CAT words directly. The earlier 48-byte journal remains a separate test.

## New experiments in 0.18.0

After the installs below, run these commands from this directory. Use a fresh output filename each time.

- `python near.py near-local.csv` runs 216 paired tuning cases without SPE firmware. Compare the output with [the recorded trials](near.csv).
- `python -m unittest test_virtual_config` exercises interrupted updates and checksum failures in the separate in-memory configuration store.
- `python watch_pair.py "path/to/private-library" watch-local.csv` requires all 31 matching packages and the native helper built with `python fast_blocks.py` from the parent directory. A stock pair supplies CAT settings before a replacement CPU1 tests both inputs with an original CPU2. The PA stays inhibited. See [results and limitations](../docs/EXPERIMENTS-31.md).

## Run

Use Python 3.12 from this directory. The compiler and ELF reader can be installed locally. The commands below assume a fresh checkout. Skip both installs on the prepared workstation.

~~~powershell
python -m pip install -r ../requirements.txt
python -m pip install --target .tools -r requirements.txt
python run.py --panel
~~~

1. Start with the small model. CPU2 checks the supply and SPI link. CPU1 loads the initial virtual tuning memory. Both should show READY.
2. Open Scope. Select RF1 as trigger, choose 200 ms and arm. Check Enable and PTT. The display changes to TX MODEL. There is no physical RF output.
3. Press Run on the scope, arm again and select 14200 kHz. Watch RF1, RF0, the filter command, L and C. Pause the panel and use Step 1 ms to advance manually. ANT switches between the two example assignments. It also advances two ticks for the press and release while paused.
4. Cut SPI or select a fault. The pair inhibits its outputs and latches FAULT. Clear the test by resetting the pair. Reset creates a new virtual EEPROM and clears the panel inputs. Changing model does the same.

The LCD is drawn by guest code via PMP. The lower labels read each guest's diagnostic RAM. The two hex numbers are CPU1 and CPU2 fault masks. Link loss is 01, supply 02, temperature 04, protection input 08, invalid input 10, tuning memory 20 and peer fault 40. The scope's PA voltage and current channels are placeholders in this bench. No calibrated PA plant is attached.

## Build, modify and test

~~~powershell
python build.py
python run.py --model small
python run.py --model 2k
python run.py --model 1k-taurus
python test_c.py
python compare.py
~~~

The CLI rebuilds both images each time. It runs a fixed startup, TX, frequency, antenna and link-loss scenario and writes a scope CSV and fault LCD image under build. The compiler is Zig 0.14.1's Clang front end and LLD. The private build folder contains two ELF files. No compiler or SPE data is checked in. The simulator runs the program sections from virtual flash readback after erasing, writing and verifying pages. The tests interrupt each side's installation before finishing and require verification to fail.

| Source | Responsibility |
|---|---|
| [startup.S](startup.S), [lab.ld](lab.ld) | Vector at +0200, application entry +1000, idle +1100, code +2000, stack and zeroed RAM. No initialized writable data. |
| [build.py](build.py) | Cross-compile and validate ELF layout. MIPS delay-slot filling is disabled because a peripheral store in a return delay slot caused a Unicorn exception. |
| [lab.h](lab.h), [hal.c](hal.c) | SPI2, UART1 diagnostic bytes, ADC, GPIO, LCD and LED via PMP, I²C expanders, virtual EEPROM reads and a restricted scratch writer and a virtual key edge. |
| [common.c](common.c) | Timer-driven two-phase SPI exchange, matching role and tick, link qualification and fault reporting. |
| [cpu1.c](cpu1.c) | LCD, input selection for the example, switching, tuning record validation, inhibit and transmit request. |
| [cpu2.c](cpu2.c) | Virtual power sequence, temperature and protection checks, PTT and transmit grant. |
| [run.py](run.py), [controls.py](controls.py) | Simulation harness, panel and scope. |
| [test_c.py](test_c.py), [compare.py](compare.py) | Regression checks and comparison to saved command traces. |

The emulator supplies a shadow register context. Each guest arms its own core timer every 18,000 simulated counts. On alternating interrupts it transmits a role, sequence and flags, then checks the peer word. Three valid samples and five consecutive supply-good samples qualify startup. A missing supply at tick 50 faults CPU2. Failures latch until reset. The sequence checks are a lab design, independent of SPE's protocol.

CPU1 validates three synthetic EEPROM bytes before routing. Retargeting restarts the inhibit interval. Both sides must withdraw permission before any route write. The small profile uses expander 22 hex. The 2K profile uses expander 21 bits 10–12 and reversed RF0 sense. The 1K Taurus fixture uses slots 80 and 81 for 40 m. This is separate from the legacy 1K-FA. The assumed timings, ADC thresholds, virtual power lines and 20 m Taurus slot are examples. For the routing demo the only accepted frequencies are 7140, 7160 and 14200 kHz. The keypad models ANT only. The routing demo has no general band plan or configuration writer. The separate [scalar tuner](../docs/SCALAR.md) runs only under its own harness with synthetic ADC drive and no PA grant. It uses virtual scratch bytes 0x300–0x302.

Run **python run.py --serve** to expose CPU1 UART2 on localhost for the [SPE-dash LAB transport](../docs/DASH-CHECK.md). [remote.c](remote.c) implements STATUS (90 hex), LCD (80), an acknowledgement for RCU off (81) and ANT (04). The model, band, operating state, TX, antenna and fault can vary. Meter readings are placeholders. The example has no settings reader or modem-line wake. Use **python run.py --serve --spi-loss** to simulate a broken internal link and check the dashboard alarm.

## Reading the comparison

The report compares six phases for each of 28 saved SPE package labels against three C profiles. It reuses each C profile's results for its assigned family. The first and last times cover sampled route command changes. The test fails if a C route command changes while the sampled inhibit levels are wrong. It does not require C and SPE timings to match.

For example, the small C profile changes the filter at 5 and 26 simulated ms, then L and C at 28 and 29 ms. The June 1.3K V3 reference showed 274, 295, 295.5 and 296 ms. The C fixture receives a requested frequency in a private register. SPE measured a simulated RF input. The difference includes detection, scheduling and different control policies. It cannot establish a speed improvement or a safe minimum relay delay. Contact motion, RF decay and real protection latency remain unknown.
