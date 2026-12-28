# ATU memory and changing conditions on the virtual CPU pair

**Keep the two-probe reference calibration.** The detailed fit gave no useful improvement in these trials. A firmware label cannot tell us which relays are installed. The simulator varies component errors and switching behavior separately from the firmware profile. All tests use virtual ADCs, virtual I2C and a simulated 256 KiB EEPROM with PA permission inhibited.

## Try a persistent tune and recall

From tools/startup-lab use the [C lab](../c-lab/README.md) toolchain and NumPy. Use a fresh file for the simulator. The example uses June 2026 1.5K Taurus profile 6, post-boot identity 61, bank B, ANT6 and 5.487 MHz.

~~~text
python c-lab/tune_session.py example.db new --profile 6 --identity 61
python c-lab/tune_session.py example.db tune --scope 1 --antenna 6 --khz 5487
python c-lab/tune_session.py example.db recall --scope 1 --antenna 6 --khz 5487
~~~

The example selected slot 275 at 0x1D039. A separate process recalled the same 1.028 simulated SWR, with zero writes and no revision change. The default impedance is synthetic for this frequency. Use --r and --x in ohms to change it. The new command creates an ATU test fixture with erased bytes and one identity value. It does not initialize an amplifier. Use a disposable workspace when experimenting with an existing simulator snapshot. There is no device interface.

- Use the ID from [the catalog](../evidence/firmware-index-37.csv) and a measured post-boot identity from [the admission audit](../evidence/admission-37.csv). Multiple boot fixtures can yield the same effective identity. The generator checks the 118 observations for conflicting decisions and emits 100 distinct profile and identity combinations. Unrecognized combinations stop before saving.
- Scope 0 or 1 selects bank A or B on banked profiles and input 1 or 2 on the 2K. Antenna numbers run from 1 to 6. These are simulated assignments independent of installed antennas and menu availability.
- A cold selection uses the first matching row. To replay a live transition, supply --previous with the previous selector for that same scope and antenna. The caller supplies this context explicitly. The guest holds the previous selector inside its inclusive hold interval. Malformed hold intervals are ignored. At 14.050 MHz profile 6 normally selects 74. Approaching from 73 holds 73 through 14.059 MHz. The 2011 2K profile has overlapping endpoints and selects 73 cold at 14.050 MHz.
- The guest uses regular decoded rows from the two Startup Lab frequency tables, including candidate rows that have not all been verified in vendor firmware. Special rows are excluded. Active tuning is limited to 1.8 through 30 MHz. Recall can also address mapped 6 m records. This is a new mode 4 for the test pair, separate from the normal route demonstration, the menu UI and the prior scratch mode.
- [CPU1](../c-lab/tune_memory.c) computes the address and saves L, the low byte of C, and the two high bits of C plus capacitor placement in bit 6. It reads each byte back. An erased or unsupported record fails recall. A record of all zeros remains ambiguous. The host checks the rest of the image before committing a new revision to SQLite. Sequential virtual I2C writes are not a hardware power-loss guarantee.

## Evidence

[The 684 cases](../evidence/dynamic-study.csv) use the same replacement CPU pair with firmware-specific selector and admission data. The paired harness checks permit flags and all EEPROM bytes. The original manufacturer code was used for the earlier admission audit and the independent address traces, not as the replacement search engine.

| Group | Cases | Result |
|---|---:|---|
| Memory | 444 | 37 labels x two scopes x six antennas at 14.050 MHz. All saved and recalled on fresh CPU pairs. |
| Boundaries | 5 | Four directional hold checks plus extended 60 m storage. All recalled without writing. |
| Admission | 100 | A 4:1 load produced 57 early rejections at the 3.50 limit and 43 completions at the 5.00 limit. |
| Dynamic | 39 | Three simulated units x 13 scenarios. Nine completed and 30 stopped without writes. |
| Calibration | 96 | 48 pairs across three units, four frequencies and four loads. Both methods completed every case. |

The address function matched all 293 prior state-9 vendor traces at their recorded frequencies on scope 0, ANT1. This does not verify every possible vendor slot or route. The 2011 first-match correction was informed by these traces. Thresholds are taken from actual entry comparisons. The synthetic antenna ADC path retains the test bench's envelope correction and does not model every board's analog gain.

## Switching and moving loads

Mode 4 opens both capacitor placements, waits 9 simulated ms, issues the new L/C and placement commands, then waits another 15 ms before 60 ms of sampling. The default five-window path takes 420 ms. A simulator-only contact monitor vetoes sampling or saving if movement is unresolved. No physical contact feedback is assumed. The test varies individual operate times from 2 to 10 ms, release times from 1 to 6 ms and a simple bounce from 0 to 2 ms. These are stress inputs, not specifications. The harness checks for simultaneous placement closure and evaluates the intermediate network at half-millisecond intervals. Peak SWR is an instantaneous modeled load value, not an RF transient or a contact-damage prediction.

Drive ripple, a 10 W to 5 W step and changed contact characteristics completed for each unit. A 1 kHz drift, changed bank, changed antenna, carrier interruption, PTT release, late release during verification, lost SPI, stuck contact and slow contact all stopped without saving. A load change to 25 - j15 ohms during acquisition also left memory unchanged in these trials. This does not establish a universal detector for changing loads. The simulator has no real hardware switching or safety validation.

## How useful is a 50-ohm component fit?

[unit_cal.py](../simulator/unit_cal.py) tests three synthetic units at nine frequencies. Per unit and detector profile it collects 252 scalar observations of a 50-ohm termination. The optional SciPy fit estimates seven inductances, ten capacitances, 17 series or bypass contact terms, a single lumped stray capacitance and two Q values. The test assumes the circuit topology, ideal termination and loss model are known. It cannot identify distributed parasitics or predict replacement part models.

| Median absolute error | Nominal detector | Stress detector |
|---|---:|---:|
| L | 0.057% | 0.180% |
| C | 0.145% | 0.392% |
| Lumped stray C | 0.018 pF | 0.146 pF |
| L bypass contact resistance | 16.9 mOhm | 23.9 mOhm |
| C contact resistance | 22.8 mOhm | 26.7 mOhm |

The median relative contact error was approximately 100%. Resistive loss and Q are hard to separate with this stimulus. Do not use these values as contact diagnostics. The guest receives only effective probe coefficients and optional lumped stray capacitance, not fitted contact values. The detailed method uses the fitted L/C elements to calculate the probe coefficients. Neither method receives the unknown load phase.

| Completed paired searches | Two probes | Detailed fit |
|---|---:|---:|
| Mean SWR | 1.0484 | 1.0501 |
| Worst SWR | 1.1449 | 1.1449 |
| Median active time | 420 ms | 420 ms |
| Mean active time | 624.75 ms | 612.50 ms |

At 75 ms per calibration window the detailed sweep alone takes 18.9 simulated seconds per unit, compared with 150 ms for the two reference readings at a given frequency. These costs are excluded from the active search times. A changed unit warrants rechecking the match. No relay model database is required.

## Reproduce

The optional full experiment requires SciPy. The ordinary tune and recall commands do not. Run the following from tools/startup-lab with the established Python environment. The last number is the host worker count. The tests rebuild the pair, so run them separately from the study.

~~~text
python simulator/unit_cal.py cal.csv
python c-lab/dynamic.py study.csv 6
cd c-lab
python -m unittest test_c test_fit test_dynamic
~~~
