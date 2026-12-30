# What the simulator actually exercises

[Repeated overdrive, bias recovery, IC5 and timed peripheral tests](DRIVE-BURSTS.md)

[38-profile RA14 to RF1 traces, analog bias path and peripheral trials](DRIVE-RESPONSE.md)

[Generated results](fidelity/README.md) / [Stock runs](fidelity/stock.csv) / [Signal and LCD snapshots](fidelity/phases.csv) / [Replacement firmware](fidelity/replacement.csv)

Use this audit to answer two questions. Did the firmware reach the state under test? What did the simulator supply when the firmware accessed a peripheral? The counts cannot be converted into a percentage of hardware accuracy.

[Follow-up on all 963 missing accesses](closure-45/README.md) · [Instruction evidence](closure-45/resolved.csv) · [AUTO fault matrix](closure-45/active.csv)

## What worked

Both processors ran for all 45 stock package labels, including the February 2019 standard 1.5K-FA. Three labels duplicate other images. Each run returned a 371-byte LCD response to command 0x80, changed the displayed band from 40 m to 20 m after a CI-V message, opened SET, returned to standby with DISPLAY and showed PA OUT after OPERATE. Both UART receive registers on both chips were read in the supplementary run. This checks reception and application state under the selected fixtures. It does not qualify physical USB, bit timing or every CAT protocol.

### Protection timing matters

RF1 was low at the keyed sample. The fixture then asserted CPU1 RA14 low and kept PTT asserted. At 500 simulated ms, 29 profiles showed RF1 high. Sixteen still showed it low, including all thirteen 2K packages, the October 2015 and July 2018 1.3K releases and February 2019 standard 1.5K. At 1,800 ms all 45 showed RF1 high. The test then removed the fault, RF input and PTT. These snapshots do not give exact trip times or rule out intermediate transitions. RF1 is a digital command. The test cannot establish when physical bias or RF disappears.

A warning screen is a poor substitute for the pin trace. Four labels (12, 13, 32, 33) displayed standby at the held sample while others showed an input warning. Compare the LCD, RF1, RA14 and EEPROM columns together. The EEPROM column counts observed write requests per phase, including same-value writes.

## Reading the access report

[Access inventory](fidelity/access.csv) groups guest accesses by processor, byte offset from 0x1F800000, width in bytes and direction. The register name groups aliases at the register base. [Events](fidelity/events.zip) preserves the phase, access count and first observed instruction address per combination. Repeated polling explains many accesses to a single register. The two runs per label both include boot. Neither trace is a cycle-by-cycle bus waveform.

| Treatment | What it means in the Python reference trace |
|---|---|
| device | A software endpoint handles data or interrupt state, such as UART RX, EEPROM data or SPI2. |
| simplified | The simulator implements selected effects, such as immediate ADC completion, queued serial status or interrupt flags. |
| fixed-ready | The basic PMP handler returns ready status. PMMODE reads return zero and PMDIN reads return three. These counts say nothing about physical LCD bandwidth or the optional timed controller. |
| fixture | A GPIO input comes from the virtual board, keypad or test harness. |
| output | The firmware wrote a port or latch. A connected load is not implied. |
| readback | The reference path may rely on stored state, a default or a value prepared elsewhere. Review I2C status, SPI1 receive, UART byte reads and capture status in particular. A latch read can legitimately use stored state. |
| configuration | A known control register or alias was written. The full set of hardware side effects has not been established. |
| unknown or unsupported | The audit requires review. Recognized flash programming and software reset paths are outside this operational scenario. |

These labels come from [review rules](../simulator/fidelity_report.py) for [peripherals](../simulator/peripherals.py), [the processor](../simulator/continuous.py) and [the board](../simulator/lab.py). They describe the implementation, not a runtime proof that each individual bit was consumed. The web server's accelerated backend and AUTO use other paths.

### What wasn't executed

The [direct-reference scan](../simulator/fidelity_static.py) follows a MIPS LUI for up to eight straight-line instructions. It groups candidate accesses within each application by offset, width and direction. A match means the address combination appeared somewhere in that application. It does not prove the listed instruction executed. Indirect addressing, other instruction sequences, data embedded in code and untested operating states limit the scan.

Of 7,657 candidate combinations, 963 were absent from these traces. Flash and reset registers account for 705. UART transmit accounts for 121, Timer4 and IC5 capture for 77 and I2C1 for 60. See [unseen references](fidelity/unseen.csv). A simulated capture interrupt alone need not make the firmware consume a timer or FIFO value. The next tests should exercise actual gated RF samples and tachometer sequences, outbound CAT requests, I2C busy and missing-ACK cases and a separately isolated reset scenario.

## Host dependencies and replacement firmware

The [execution-copy audit](fidelity/host.csv) compares both in-memory application images with their package contents before execution. It records CP0 emulation hooks, interrupt and LATG delay-slot handling, and two I2C sites in the 2011 2K CPU1. These substitutions are in the simulator's execution copy only. Guest memory hooks exclude host memory operations, including assisted delay-slot stores. The scheduler supplies time and interrupts. Fixture EEPROM, virtual contacts, synthetic ADC levels and input queues remain external dependencies.

The separate AUTO tests cover 37 profiles. They compare WATCH and AUTO state at boot, band change and input selection, check both CAT frequencies, exercise settings commits and recovery, and check an analog tuning scenario. WATCH uses private simulator memory. Neither AUTO processor accessed that monitored region during the paired observation window. This finding cannot rule out every host dependency or establish installability. IDs 37 to 44 run stock only. See [AUTO dependencies and recovery](auto-45/README.md).

The 99 synthetic hardware identity cases retain one known difference. For June 2026 2K profile 5, identity 23, stock uses an ATU admission limit of 5.00 and AUTO uses 3.50. These are comparisons in firmware, not recommended physical operating limits. [ATU study](../c-lab/ADMISSION.md)

## Shared board and analog assumptions

[Board profiles](../simulator/board_profiles.py) centralize family-level filter layout, output knees, reference voltage, current-sensor transfer and the RA6 distinction. Firmware-specific calibration gains, filter directions and fan overrides remain separate. Identical binaries may have different model labels. The [Taurus comparison](TAURUS-BOARD.md) explains why compatible I/O alone cannot identify the PCB.

The PA plant and web RF path share the current conversion. Both Taurus models use a midscale offset. The optional [PA supply](../simulator/pa_supply.py) accepts a nonnegative sensor_ms time constant for simulated current and voltage lag. For example, sensor_ms=10 reaches about 63% of a step after 10 simulated ms. Repeated samples at the same time do not advance the response. Zero remains the instantaneous default. This parameter is for sensitivity experiments and has no measured factory value. The digital protection test above injects pin states and ADC counts independently of this analog model.

## Reproduce offline

Install the simulator and C development dependencies. From the repository root, validate the saved report without proprietary firmware.

~~~sh
python tests/qualify_fidelity.py
~~~

For a fresh full audit, choose a new output folder. Provide the directory containing the 2019 PK3 and [seven early 2K-FA packages](early-2k/README.md). The simulator also checks the bundled files by digest. No path is written into the public report.

~~~sh
python tests/qualify_fidelity.py --work results/fidelity-run --library /path/to/firmware --workers 4
~~~

The runner launches two stock workloads, scans the original code, builds the local test guests, runs the AUTO groups and generates a report under the new folder. Use --built to reuse precompiled development guests. The recorded run used existing local binaries. Their hashes are in [the input archive](fidelity/inputs.zip). CI checks the saved stock evidence and runs its own separate firmware-free qualification.

The primary test accommodates the DISPLAY hold time selected by each keypad scanner. The supplemental test starts fresh, queues a test byte on all four UARTs, requests capture interrupts explicitly and presses BAND+. The final key is a stimulus only. The clock measures simulated milliseconds. A real-time performance guarantee is outside the scope of the report.
