# Comparing original and replacement firmware in Startup Lab

[Run the unified pair](UNIFIED.md) | [Profile inventory](../docs/FIRMWARE-REGISTER.md)

**Offline experiment only.** Run the supplied programs on private virtual EEPROMs. No flash procedure, physical serial port, RF source or amplifier is required. Never install the simulation binaries on an amplifier. The test reports describe behavior observed in these fixtures. They cannot establish safe limits, relay timings, calibration or recovery procedures for a physical amplifier.

See [the 37-build switching and protection study](SWITCH-37.md) for the current implementation. The tables below describe the earlier baseline. With ANT persistence enabled the new replay matches the original net EEPROM address lists in all 481 steps. This does not compare transient writes or prove overall equivalence.

## What the paired replay measures

Each of 37 catalog entries supplies one original CPU1 and CPU2 pair. The comparison uses a separate replacement pair running its own MIPS programs with the corresponding profile. The catalog counts labels, including shared images. Profile 25 is the 1K Taurus. The older 1K-FA is outside this experiment.

Both sides start with the same synthetic 256 KiB EEPROM initialized for the profile. Markers in ANT1 slots 40 through 94 use the slot number as L, slot plus 100 as C and side zero. These values identify a selected row. They are not real matching solutions. The original receives 2200 ms for initialization and the replacement receives an additional 100 ms after initialization. There is no comparison of reset-to-ready latency.

The 13 steps consist of five Icom reports, ANT, ensuring OPERATE, asserting PTT, reporting a different band while keyed, releasing PTT, POWER, OPERATE to return to standby and pulling both simulated protection inputs low. The radio repeats its last report every 200 ms during each step. If the previous STATUS already reports OPERATE, the harness skips the toggle for that side. The exercise uses PTT without injected RF power. The separate PA trial supplies virtual RF readings.

The recorder samples expander words 0x20, 0x21 and 0x22 at half-millisecond boundaries. It requests STATUS 110 ms before the end of each step, then records the end-of-step decoded LCD, relay state and net changed EEPROM addresses. It cannot see a change reversed within a sampling interval. A matching address list cannot establish equality of written data or rule out a same-value EEPROM write. The viewer shows decoded text. Tildes replace unsupported cells.

## Findings

| Comparison | Agreement | Meaning |
|---|---:|---|
| CAT boundary sweep | 666 / 666 | 18 reports per build, identified by the marker in the L register |
| Final L, C and capacitor placement | 481 / 481 | Four decoded fields after each of 13 steps per profile |
| Entire final expander words | 409 / 481 | The 72 differences are bit 7 of the 0x21 word during PTT and the subsequent keyed step |
| Exact relay traces | 188 / 481 | Includes initial state, intermediate commands and half-ms times, including unchanged steps |
| Net changed EEPROM address lists | 444 / 481 | All 37 differences occurred on ANT |
| STATUS band, antenna and power level | 468 / 468 each | Only pairs with comparable frames are included |
| STATUS TX | 432 / 468 | Original remains in TX during the keyed band request. Replacement indicates HOLD |
| STATUS alarm | 432 / 468 | Replacement latches an alarm on the protection stimulus in standby |
| STATUS operating mode | 216 / 468 | Initial mode and HOLD account for the differences |
| Exact decoded LCD text | 0 / 481 | The replacement uses its own operator display |

The original 2011 2K-FA produced readable LCD responses but no comparable 67-byte STATUS body. Its 13 steps remain in the relay and EEPROM comparisons. No assumption about the missing STATUS values was used in the score. With this synthetic EEPROM, all 36 originals with STATUS reported OPERATE at the first observation. The replacement begins in standby.

### CAT and ATU memory selection

The first 20 m replay agreed on 184 of 481 samples. Reusing the counter hold window for CAT had kept the previous match when the Icom report crossed a nominal row boundary. The replacement now evaluates the nominal CAT range on a change of reported frequency. It retains the extended hold range for a nonzero virtual counter reading. A route change drops the prior hold. These tests directly establish CAT behavior on the reported frequencies. They do not establish how every firmware handles every counter edge.

| Build family | 7.099 to 7.100 MHz | 14.049 to 14.050 MHz |
|---|---|---|
| 1.3K, 1.5K, 1.5K Taurus and later 2K | 58 to 59 | 73 to 74 |
| 1K Taurus | 78 to 79 | 93 to 94 |
| 2011 2K | 58 to 59 | 73 stays 73, then changes to 74 at 14.051 |

Two adjacent 2011 rows include the same endpoint. The verified rule for 7.100 MHz is scoped to that frequency and profile. Other shared endpoints need individual verification. Scope is the bank for 12-band profiles and the input on the 2K layouts. Use the scope returned by the active route when reading an ATU memory.

### Switching and storage

No pair changed the three sampled expander words during the keyed 7.100 MHz step. The original changed an output bit during PTT on 36 builds. The replacement deliberately leaves it clear. The following measurements are from releasing PTT until the last observed expander change. They include firmware scheduling and the timing of repeated CAT messages. Actual contact settling, PA inhibition and safe operating delays cannot be determined from these numbers.

| Family | Labels | Original minimum / median / maximum (ms) | Replacement (ms) |
|---|---:|---:|---:|
| 1.3K-FA | 13 | 65.5 / 304.5 / 325.5 | 29 |
| 1.5K-FA | 13 | 63 / 68.5 / 325.5 | 29 |
| 1.5K-FA Taurus | 4 | 325.5 / 325.5 / 325.5 | 29 |
| 1K Taurus | 1 | 325.5 / 325.5 / 325.5 | 29 |
| 2K-FA | 6 | 70 / 104 / 104 | 39 |

In the 20 m ANT step the original changed byte 0x8109 on 36 builds and 0x800A on the 2011 2K. The baseline kept this override volatile. The current writable replacement saves it. The read-only override remains temporary.

## PA model and fault controls

Open the simulator panel and set the frequency with detector power zero and PTT released. Expand **PA model and fault tests**. Set the drive, choose **Use PA model**, then OPERATE and **Hold PTT**. Allow the modeled supply to settle. Release PTT before changing levels. Applying the general simulated inputs switches back to manually supplied detector samples. The model consumes the complex load and current L/C contact configuration. Manual input mode remains available.

The PA model is a host-side source of virtual ADC samples. The C firmware chooses a level, runs the protection checks, handles the remote inputs and reports simulated state. CPU1 and CPU2 continue to deny PA permission. The model does not operate any real bias, supply or ALC output.

* Assumed supply targets are 30, 35 and 48 V on 2K profiles and 32, 38 and 48 V on other profiles. The 1K Taurus cycles LOW and MID in this experiment. The starting labels and first POWER change came from the synthetic replay.
* The fixture uses 60 ms rise and 300 ms fall time constants, 0.05 ohm supply resistance, 68 percent efficiency, a 55 A ceiling and a 0.5 A bias contribution. Bias waits 4 ms after the virtual rail is within 1 V and the contact bank has settled. Demand starts at 8 ms. These numbers are assumptions for tests.
* Drive times 50 gives requested output. Level ceilings are 35, 65 and 100 percent of a model-specific nominal rating. The ALC readout is the clipped demand in watts. The model omits the real radio feedback circuit. A 500 J/K thermal mass, 23 C ambient and cooling conductance of 2 to 12 W/K drive the sensor. Voltage, current and temperature are quantized before the guests see them.
* Fault injection covers lost CPU2 reports, undervoltage, excess temperature, protection inputs and frozen L/C contacts. The last case is observable only when a new relay command requires contact movement. A search can fault on unsettled contacts before the general 100 ms contact timeout. OFF or a latched fault allows reset. A reset clears fixture faults and reloads persistent data.

All 185 interrupted searches across 37 profiles latched a fault and left both the virtual EEPROM image and persisted revision unchanged. Separate tests cover carrier loss, a restart during a search, a malformed ATU record, simultaneous local and remote keys, invalid edits, stale revisions and read-only access. Restarting a guest during a search does not model a torn flash or database transaction.

## Protocol additions

The UART test uses the LAB2 byte channel. See [the serial and management guide](UNIFIED.md). Read commands are compared by structure, with a quiet interval before the next request. The simulator can respond to commands unsupported by an original build.

| Command | Replacement behavior |
|---|---|
| 01, 04, 09, 0A, 0C, 0D, 0F to 11 | Input, antenna, tune, soft shutdown, display, operate and menu keys |
| 02, 03 | BAND step to a representative virtual counter frequency. Clear the counter to resume CAT |
| 05 to 08 | Single-step manual L/C adjustment in settled idle standby. DISPLAY cancels and qualified TUNE saves in writable sessions |
| 0B | Cycle the simulated power level while idle |
| 0E | Open CAT selection for the current input in the replacement editor |
| 80, 90 | Synthetic LCD and STATUS |
| 81 | Eight-byte report using three configurable virtual input bits |
| 82, 83 | Simulated backlight on/off, no key echo |
| 84 to 89 and 91 to 93 | Optional isolated rehearsal for service commands. The normal configuration ignores them |
| 94 | Read the working serial, defaulting to the virtual C5 and C6 bytes with the 9999 fallback. A valid five-byte form also supplies four display octets. Zero bytes do not truncate the reply |
| 99 | Twelve-row CSV with last simulated per-band and per-level readings. Unmeasured entries and multipliers are zero. The 60 m PWOUT and IPA fields are empty |

In the seven-command replay (259 original / replacement request pairs), all 37 originals returned a checksum-valid LCD frame. Both backlight commands were silent throughout. There were no net EEPROM differences over any request. The 2011 2K did not return a recognizable STATUS, 81 or 99 response. The older protocol remains incompletely understood. Do not assume a missing response means the amplifier is offline.

| Family | Original 94 replies | Original STATUS replies |
|---|---:|---:|
| 1.3K-FA | 8 / 13 | 13 / 13 |
| 1.5K-FA | 7 / 13 | 13 / 13 |
| 1.5K-FA Taurus | 4 / 4 | 4 / 4 |
| 1K Taurus | 1 / 1 | 1 / 1 |
| 2K-FA | 1 / 6 | 5 / 6 |

The per-build protocol.csv records response categories, byte counts and observed EEPROM deltas. CPU1 and CPU2 configurations are synthetic. A reply on one configuration does not imply every hardware or interface setting will produce the same reply. The first trial used a 150 ms window and split some LCD replies. The final comparison waits for 100 ms of UART silence after receiving bytes and allows up to two seconds per request.

The replacement's 99 table is a format fixture. It cannot recover factory calibration. The display address is available through lab as display_ip. It does not change network configuration. Optional antenna suffixes, serial truncation quirks and persistent service edits are outside this implementation. Acknowledged keys can still be rejected by the state machine. Check subsequent status. No service command can be used through this interface to overwrite factory data.

For service-command tests, the LAB client can call `c.call("control", command="rehearsal", on=True)` in idle standby. This copies the service fields into separate registers. Read `c.call("lab")["rehearsal"]` to inspect the temporary CAL, working serial and rehearsal save slot. Disabling rehearsal or restarting clears all three. Both live EEPROM and the database are unchanged. Real vendor firmware may persist service commands. Never forward a simulated session or its UART traffic to an amplifier.

The private LAB management channel adds control commands pa, ptt, frequency, level, inputs and fault. The fault kinds are link, supply, hot, protect and contact. These controls use the simulator server. A physical amplifier has no obligation to understand them.

~~~python
from settings_lab import Client

with Client() as c:
    c.call("control", command="frequency", khz=14050)
    print(c.call("lab"))
    c.call("control", command="pa", on=True, drive=8, cooling=0.4, temp=25)
    c.call("control", command="inputs", bits=5)
~~~

## Reproduce the experiments

Use the development checkout from the c-lab folder and install the dependencies in [the setup guide](UNIFIED.md). The original runs require the private library. The catalog verifies input SHA-256 digests before starting the originals. The replacement alone and all tests below the comparison block can be run without those files.

~~~powershell
$env:SPE_FAST="native"
python -c "from unified import build; build(watch=True)"
python pair_diff.py "$fw" results 4
python pair_diff.py - results 4
python pair_diff.py compare results 1
python edge_replay.py "$fw" results/edges.csv
python wire_replay.py "$fw" results/protocol.csv 4
python replay_report.py results
~~~

Set $fw to the folder containing the 37 private packages. Open results/index.html locally to compare the two screens and relay words at any recorded time. Original and replacement records are also stored as JSON lines. In comparison.csv a 1 is agreement and a 0 is disagreement. A blank indicates no comparable status value. The valid column specifically indicates that both STATUS frames were available.

~~~powershell
python -m unittest test_unified test_replay test_c test_fit test_dynamic test_standby test_supervisor
python fault_replay.py results/faults.csv
$env:LAB_THERMAL_RATE=1
python pa_soak.py results/endurance.csv 120 4
$env:LAB_THERMAL_RATE=100
python pa_soak.py results/thermal.csv 44 4 4 6 7 8 25
$env:LAB_THERMAL_RATE=1
~~~

The endurance jobs used a single build from before the optional service rehearsal and serial fallback were added. The additional handlers were compiled separately during those runs. Replaying all 481 steps with the new guest produced a byte-identical replacement log. The final serial checks include the service rehearsal tests. Repeating the 185 fault injections also produced the same fault masks and EEPROM revisions.

All 37 normal-rate sessions completed 120 cycles each. This is 4,440 cycles and 7,427.38 simulated seconds in aggregate. Each individual pair ran for 200.74 seconds. Sampled temperature peaks ranged from 35.24 to 39.54 C. No test observed a PA grant. All persisted images matched their post-tune references. The final suite passed 41 tests. In a separate browser round trip, SPE-dash displayed 400 W of simulated output, detected tune completion and reported a protection alarm on SPI loss.

The soak starts with an automatic tune. It then exercises power selection, PTT, RX and TX, changes the virtual load and cycles through 14.050, 7.100, 18.100 and 28.400 MHz. It verifies the persisted image after each session. In the accelerated test only the thermal integration rate changes. The five selected profiles ran 74.2 s of guest time each, representing 7326 thermal seconds after initialization, with sampled peaks around 50 to 54 C. Accelerated heat tests cannot detect timer wrap, memory leaks or long-duration SPI failures. For a single continuous two-hour guest session, run 4322 cycles on one ID at rate 1 and allow sufficient wall time.
