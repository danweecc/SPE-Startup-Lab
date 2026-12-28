# Settings saves under overlapping interrupts

[Original firmware issues](STOCK-FIRMWARE-ISSUES.md) · [Previous measurements](STARTUP-HEADROOM.md) · [Hardware reference](README.md)

This is an offline test of the replacement CPU1 AUTO Full and CPU2 AUTO on 37 firmware-derived profiles. The separate UART and PWM comparison below runs the original processor applications. No amplifier was connected.

## CPU1 execution budget

At nominal 72 MHz, 400 µs allows 28,800 cycles in each 500 µs scheduling interval. CPU1 had a minimum observed margin of 2,857 cycles, or 39.7 µs, to the tighter limit.

| Workload | Worst modeled cycles | µs |
|---|---:|---:|
| [Previous save](headroom-study/stress.csv) with 100 dashboard requests/s and two CAT streams | 30,759 | 427.2 |
| [Same save](save-study/stress.csv) after optimization | 21,138 | 293.6 |
| [Simultaneous interrupt flags](save-study/collisions.csv) | 25,779 | 358.0 |
| [Four levels of nesting](save-study/collisions.csv) | 25,943 | 360.3 |
| [Reset vector to idle](save-study/startup.csv) | 15,045 | 209.0 |
| Startup with paced I²C | 20,985 | 291.5 |
| Startup without wire delay | 21,010 | 291.8 |

The matched save peak fell 31.3%. The linker reports 1,820 bytes free before the panel buffer, down 32 bytes. The earlier 427.2 µs test did not force a protection event. The [cycle estimator](../c-lab/cycle_model.py) charges translated instructions, redirects, peripheral operations, interrupt entry and modeled flash misses. It observes execution without changing device scheduling. The results bound the sampled workloads. They do not establish a mathematical worst case, physical cache timing or immunity to arbitrary interrupt storms.

### What changed

* [CPU1 fields and ADC](../c-lab/lab.h) use direct accesses for known SRAM offsets. Computed fields preserve bounds checks and the latch side effect. The ISR writes a separate acquisition bank. The foreground still validates a coherent scan before publishing it.
* [Telemetry](../c-lab/telemetry.c) reserves the whole frame in the existing [UART ring](../c-lab/hal.c), computes the same CRC while writing and publishes only when foreground returns. The ring can wrap within a frame. A separate 72-request test interleaved boot and state reports across two ring boundaries, checking lengths, CRCs and sequence numbers.
* [LCD service](../c-lab/tiles.c) can yield one unexpired transfer pass on a dashboard reply. It cannot yield two consecutive passes this way. The first two fault passes limit transfers to one pump each while protection logging and storage unwind. Protection interrupts and the PMP deadline check remain enabled.
* All [111 dirty-memory restarts](save-study/sram.csv) passed. The first committed screen still appeared 378–378.5 ms from simulated power-on.

### Which collisions were tested?

[The harness](../c-lab/save_collision.py) uses paced storage, opposite 30 ppm clock offsets, a menu save, 16 full dashboard requests and ICOM frequency messages to both inputs every 10 ms. For each profile it runs one control and two injection patterns at each of two points. These are the previous costliest full reply at tick 657 or 777 and the new peak from the matched run at tick 508, 626, 628 or 629. The test checks the whole save window, including intervals after the injection.

* Together, the ADC, core timer, UART RX and both external interrupt flags are pending at one instruction boundary. The dispatcher arbitrates them by priority.
* Nested, ADC service triggers the timer, the timer triggers a UART receive and the receive handler triggers both protection causes. INT4 is raised again just after its acknowledgement in both experiments. This exercises a new event during service. A hardware flag cannot count arbitrary events that coalesce before acknowledgement.
* All 74 nested injections reached four levels. Each target interval also serviced one SPI interrupt, three ADC interrupts, two timers, five or six UART entries, one INT3 and two INT4 entries. The replay uses synthetic flags and a repeated ADC bank. SPI traffic and TX pacing continue under the modeled clock. This is a deliberately adverse alignment, not a field frequency estimate.

**All 185 runs passed with 2,960 CRC-checked replies.** Both protection sources together intentionally latch a trip. At tick 508 on 13_05_21_A.pk3, 01_07_21_A.pk3 and 17_04_20_A.pk3, both injection patterns canceled the save. Those six cases matched the original bytes outside the journal both before and after reboot. The other 142 injected runs completed the save and matched their respective uninterrupted EEPROM hashes. The 37 controls committed once each. Software should check the commit result and read back after a fault.

## RF presence and repeated operation

[2,368 seeded carrier bursts](save-study/counter.csv) exercised 1.900, 7.100, 14.050, 28.500 and 50.500 MHz. [The observer](../c-lab/counter_presence.py) samples TMR4 at 500 µs intervals in the simulator. It discards closed RD0 gates, the first sample after reopening and decreasing counts. Two consecutive valid zero deltas appeared 1–3 ms after input removal. The extra delay depends on the gate phase. No valid zero delta appeared during steady simulated drive.

This technique sees counter edges earlier than the slow peak detector can discharge. The [effective divide-by-eight model](../docs/RF-COUNTER.md) differs from the schematic divide-by-four observation. The simulator also places input removal on a sampling boundary. A missing counter connection, drive below the counter sensitivity or a failed divider could look like quiet RF. Reset and closed gates must be treated as unknown. The observer has **no authority to release a transmitter**.

The burst campaign included telemetry, 4,736 carrier on/off transitions and one independent CPU reset per profile, alternating sides. [Mixed tests](save-study/mixed.csv) exercised another 148 keyed intervals, 185 commits and 5,588 telemetry reports with ATU, thermal feedback, CAT changes, seeded endpoint faults and a reboot. The 37 mixed windows total 369.357 simulated seconds, 8.35–11.23 seconds each. [Torn-page trials](save-study/cuts.csv) interrupted a settings page after two bytes and recovered all 37 images outside scratch. These campaigns test repeated transitions and short fault sequences. Continuous multi-hour endurance and physical RF behavior remain unqualified.

## Original peripheral comparison

[Per-build trace](save-study/ports.csv) · [UART and PWM replay](../c-lab/port_replay.py) · [Pin map](PINS.md) · [IC5 duty stimulus](ANALOG.md#cpu2-rd12--ic5)

| Peripheral | Observation | Remaining implementation gap |
|---|---|---|
| CPU1 RF2/RF3, UART1 | U1MODE 0x8000 and BRG 0xE9 on 37 builds. With a 36 MHz peripheral clock this gives about 9,615 baud. All consumed the status request. No reply on either UART followed this U1 request. | Initialization and RX service are established. No evidence here that PORT mirrors USB. Pin assignment on smaller boards remains inferred. |
| CPU1 UART2 comparison | Five 0x55 bytes followed by 01 90 90, one byte per simulated ms. 36 returned 76 bytes starting AA AA AA 43 2C. The 2011 2K consumed the request without a reply even on a later retry. | This one request and fixture cannot exclude other commands or modes. The 2011 exception is unresolved. |
| CPU1 RD1/OC2 and RD2/OC3 | Each application wrote the compare registers once during boot and the query window. Timer3 period 3,200 ticks, compare values 2,640 and 3,200. Nominal 11.25 kHz and 82.5% / 100% at 36 MHz. | The 2K reference identifies contrast and /ILL. Electrical polarity and downstream circuitry determine brightness. AUTO does not yet reproduce these outputs. |
| CPU2 RD12/IC5 | Existing edge replays show 420 services per 25% trial on 31 smaller builds. October 2015 and July 2018 pk2 sent 2,500 and 7,500 in SPI type 04 for 25% and 75%. No 04 in the other 29 trials. Six 2K use AN5 for the auxiliary field. | Capture is distinct from CPU1 display PWM. The external source and purpose on smaller boards are unresolved. See [type 04](PORTS.md#spi-message-04). |

The PC columns identify observed RX instructions and output-compare stores. Register initialization and IC5 columns join earlier register and duty records. No new pin assignment was enabled in the replacement firmware.

## Full EEPROM snapshots and rollback

[Full snapshot tool](../c-lab/full_snapshot.py) reuses the existing SPEEEP01 checksum and build binding. Close the simulator first. Run from c-lab with the Startup Lab Python environment. Use a clean baseline workspace or the preserved generation zero of an internal clone. Use new filenames for the archive and restored workspace.

```text
python full_snapshot.py snapshot lab.db original.spe --original
python full_snapshot.py compare lab.db original.spe
python full_snapshot.py rollback lab.db original.spe returned.db
```

Without --original the snapshot records the current clean generation. Exact rollback requires the archive to match the source workspace's original image, including factory data. A later checkpoint from the same workspace cannot replace that baseline. If starting from a clean external workspace, archive its current generation before cloning it with stock_copy.py --internal-clone. The clone uses that current image as its generation zero.

The tool rejects pending page overlays, changed baselines, checksum or identity mismatches and existing output names. It creates a separate workspace and reads it back. It copies the entire 256 KiB simulator backing image, including the 128 KiB bus window, journal and unknown bytes. The spare backing capacity does not imply installed physical memory. [Tests](../c-lab/test_full_snapshot.py) changed all journal bytes with a seeded pattern plus selected settings, calibration, ATU and upper bytes on each profile. All 37 restored exactly. This is offline EEPROM recovery only. It does not preserve a bootloader or authorize writes on equipment.

## Repeat the tests

Build AUTO, AUTO Full and CPU1 page test as in the [C lab](../c-lab/). Use the native simulator, the LT-24064A1-603 profile and a private firmware directory for the original applications. The CSV commands replace their result files. Use the matching checkout because code placement and the target ticks are build dependent.

```text
python async_stress.py ../hardware/save-study/stress.csv
python save_collision.py ../hardware/save-study/stress.csv ../hardware/save-study/collisions.csv
python startup_budget.py ../hardware/save-study/startup.csv build
python startup_sram.py ../hardware/save-study/sram.csv
python counter_presence.py ../hardware/save-study/counter.csv
python init_soak.py ../hardware/save-study/mixed.csv --events --all --mixed
python async_cuts.py ../hardware/save-study/cuts.csv
python port_replay.py FIRMWARE_DIRECTORY ../hardware/save-study/ports.csv
python -m unittest test_save_timing test_full_snapshot
```
