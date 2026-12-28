# Interrupts under load and recovery after a processor stops

[Earlier isolated probes](NATIVE.md) · [Run AUTO](NATIVE.md#compare-with-spe-dash)

These are offline tests. The interrupt, watchdog, routing and supply results describe the replacement AUTO pair configured for each of 37 profiles. Only the comparison at the end executes both applications from each original package. No physical amplifier, vendor loader or permanent EEPROM was involved.

## Interrupt collisions

[296 observations](../hardware/reset-study/busy-irq.csv) cover four windows per profile and two processors. [The probe](busy_irq.py) checks for an SPI frame, LCD writes and either EEPROM reads or a submitted page program within the same 500 µs scheduler window. The page case uses the disposable PAGE_TEST guest and stops before the programmed page becomes durable. The rows for both processors repeat the same bus counters.

| CPU1 interruption site | CPU1 peak stack | CPU1 remaining | CPU2 peak stack | CPU2 remaining |
|---|---:|---:|---:|---:|
| EEPROM read | 872 B | 1,624 B | 544 B | 1,952 B |
| LCD flush | 728 B | 1,768 B | 544 B | 1,952 B |
| SPI send | 728 B | 1,768 B | 544 B | 1,952 B |
| EEPROM page request | 744 B | 1,752 B | 544 B | 1,952 B |

CPU2 was interrupted at SPI send in all four windows. The observer records the minimum SP relative to 0x7000, checks the margin above 0x6640, verifies register restoration and rejects ADC overrun or dispatcher exhaustion. The result bounds only the paths exercised.

These are deliberately aligned collisions. The probe reasserts the ADC flag against the completed bank at the foreground entry point, then injects the timer at ADC handler entry and a UART2 receive byte at timer handler entry. CPU1 takes INT3 inside UART2, giving four levels. CPU2 queues equal-priority UART1 until UART2 returns, giving three. SPI, display and storage use foreground code. They do not add three more interrupt frames.

| From injection to C handler, simulated instructions | CPU1 | CPU2 |
|---|---:|---:|
| ADC | 48 | 48 |
| Timer | 62 | 54 |
| UART2 | 51 | 51 |
| INT3 on CPU1 or UART1 on CPU2 | 51 | 160 |
| INT3 reasserted after acknowledgement | 172 | — |

The counts include waiting in this specific schedule. They exclude electrical propagation and real processor pipeline, flash and bus timing. This test neither saturates a physical UART nor establishes worst-case execution time.

## Short pulses and pre-bias

[Pulse results](../hardware/reset-study/pulse-phase.csv) use 25 µs slices inside the usual 500 µs interval. The optional callback to Pair.advance receives elapsed microseconds. Conversion results still enter the model in groups. CPU1 now retains evidence of a sampled drive indication until foreground consumption, even when a subsequent group is quiet.

The 100 µs AN4 pulse was swept through ten offsets from 0 to 225 µs in 25 µs increments in successive 2 ms windows. The bit string 0000111110 means five detections per profile. This is a deterministic phase test, not a probability estimate. A separate 100 µs active-low RA14 pulse at one offset caused RF1 to be observed high at the next 25 µs boundary. This is the sampling granularity, not a measurement of hardware delay.

AUTO rechecks the mute acknowledgement, both inhibit bits and sampled quiet during bias preparation. A 1 ms early drive stimulus withdrew bias permission with both exciters still inhibited. The test then observes normal keying once quiet. It separately verifies the latched protection response during TX. A pulse between ADC samples can still be missed.

## Recover communication while remaining inhibited

[74 watchdog scenarios](../hardware/reset-study/watchdog-pair.csv) halt one core during TX and leave PTT asserted. The surviving core reports link loss. With recovery enabled, the harness replaces the stopped core after the simulated 32 ms watchdog expires, carries forward the retained reset record and reconnects the SPI bus. The surviving core stays in place. A second halt exercises the repeated-reset lockout, yielding 148 resets in total.

SPI clocks alone were insufficient. The earlier fault path sent only inhibited status and the rebooted processor never completed the ID exchange. CPU1 now interleaves diagnostic exchanges after sending a zero intent. CPU2 discards stale handshake progress on timeout. The test reads the linked guest symbols on both CPUs, requiring all four ID parts, a completed exchange and an update less than 12 guest ms old after 80 ms of recovery. Both faults remain latched, RF1 is high and the inhibit mask is 3 at the checkpoint. Neither a healthy handshake nor a repeated reset authorizes transmission.

The watchdog period, reset vector and SRAM retention are fixtures. The checkpoint does not characterize high-impedance reset pins, guarantee continuous analog inhibition, or test a torn EEPROM page on reset. Automatic reset is opt-in through `recover=True` and enabled in the AUTO comparison panel.

## Fewer host assumptions

* [Routing tests](../hardware/reset-study/route-pair.csv) swap the first two antenna slots and then leave only one eligible antenna. CPU1 uses the active band table and reserves another distinct eligible connector for exclusion. CPU2 released the selected exciter in the first case and kept both inhibited in the second on all profiles. This conservative policy is a limitation for single-antenna users. It does not implement every SPE SO2R, combiner or independent input arrangement.
* Cold sessions use nonzero identifiers provisioned by the harness. Supply a pair of seeds for deterministic replay. An independent watchdog reset reuses the provisioned descriptor. Physical identity and a source of fresh cold session IDs on a board remain unresolved.
* [Panel supply](pin_supply.py) observes CPU2 RF0 plus CPU1 P1 on smaller units or CPU2 RG0/RG1 on the 2K. It feeds AN1 without reading the requested level in CPU1 RAM. [All default levels qualified](../hardware/reset-study/pin-supply.csv) in 126.5–131.5 simulated ms and decayed after standby. The 1.3K targets use the reported 36.0, 44.1 and 50.3 V measurements. Other profiles use nominal values. First-order rise and fall constants of 35 and 700 ms are assumptions. The detector and switching experiments use separate controlled fixtures.

## Original versus AUTO

[Original traces](../hardware/reset-study/original-io.csv) · [AUTO traces](../hardware/reset-study/auto-io.csv) · [Comparison driver](matched_pins.py)

The driver checks each local package against its catalog hash. Both paths request OPERATE, apply PTT1 for 100 ms, hold it for another 40 ms with CPU1 RA14 low, then clear RA14 and PTT for 60 ms. A second run also drives AN0–AN4 with 180, 8, 180, 8 and 100 ADC counts during the trip. The simulated supply feedback and boot fixtures are specific to each implementation. There is no calibrated RF source.

| First observed transition from PTT1 | Original | AUTO |
|---|---:|---:|
| CPU1 RD6 high | 1–4 ms | 15 ms |
| CPU1 RF1 low | 3–7 ms | 29 ms |
| CPU2 RB14/15 leaves mask 3 | 3.5–12.5 ms on 33 builds | 34 ms on 37 profiles |

The two 30_09_20_D and two 02_12_20_C packages for the 1.3K and 1.5K kept mask 3 throughout PTT. Do not equate that observation with a physical transmitter being muted. The original RF1 latch stayed low throughout both 40 ms trip cases on all 37 builds. The test cannot distinguish a different qualifier, an analog inhibit, incomplete modelling or a response outside this window. It does not demonstrate absent protection.

AUTO raised RF1 by the first 0.5 ms sample and asserted both inhibit bits by 1 ms. In the detector case it held RD6 high until the readings cleared. Without detector drive it lowered RD6 during the trip. The longer AUTO key-up sequence warrants further analysis before changing the guard times.

CSV rows record first sample, changes and last sample per phase. Time is relative to phase start. The earlier isolated trace used its first sample as zero, accounting for a 0.5 ms offset. Frames count stock trace entries or completed paired transfers since phase start, not equivalent protocol payloads. RG0/1, RD6, RF1 and expander words 20–22 hex belong to CPU1. RB14/15, RF0 and peer AN1 belong to CPU2. ADC columns are external stimuli. GPIO and expander values describe command state, not contact position or RF exposure.

## Reproduction

Build AUTO and PAGE_TEST as in [the build instructions](NATIVE.md#reproduce-the-tests). Use the c-lab directory, the same Python path and assertions enabled. Only the final two commands require a local firmware library. Set $fw to its directory.

~~~powershell
python busy_irq.py build/busy-irq.csv
python joint_trials.py build/pulse-phase.csv pulse
python joint_trials.py build/watchdog-pair.csv reset
python joint_trials.py build/route-pair.csv routing
python pin_supply.py build/pin-supply.csv
$env:SPE_FAST = "native"
python matched_pins.py $fw build/original-io.csv original
python matched_pins.py $fw build/auto-io.csv auto
~~~
