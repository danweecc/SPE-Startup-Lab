# Nested interrupts, serial rings and protection history

[Unified pair](UNIFIED.md) | [RF and switching study](RF-PATH.md) | [2K board evidence](../docs/MOTHERBOARD.md)

This is a simulation of the replacement CPU1 and CPU2. No vendor application, physical amplifier, bootloader or calibration was modified. The analog bias gate is independent of CPU interrupt delivery. These tests do not establish physical response times or safe RF operation.

## Try the virtual panel

Start the rebuilt unified pair, open **PA model and fault tests** and expand **Protection history**. From a stable virtual transmit state choose **Both pulses between samples** and click **Inject virtual fault**. The simulator explicitly presents both edges before the next guest slice. CPU1 should retain a drive event and an SWR event and enter FAULT. SPE-dash receives the existing single STATUS code D when both apply. The full pair of causes is available in the lab panel. Conditions can also be held low until **Release forced inputs**. Releasing the pins does not clear a latched fault. Resetting the simulated pair clears its volatile history.

CPU1 keeps the newest 16 records plus total event and per-source interrupt counters in guest RAM. Nothing here writes an alarm record to EEPROM. Each record includes the cause, capture method, guest uptime, observed duration, frequency, requested drive, forward power estimate, SWR where defined, temperature and operating mode. A zero duration means the line was high again at service. It does not measure the true pulse width. A held fault has no end time yet. The sensors are read in the first foreground service, not by the interrupt handler. Injected faults can therefore coexist with ordinary SWR and drive readings.

## Controller and guest

The [Microchip PIC32MX3XX/4XX data sheet](https://ww1.microchip.com/downloads/en/devicedoc/61143h.pdf#page=8) and the [2011 2K drawings](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf) identify active-low RA14 /PW_IN_PROT as INT3 and RA15 /SWR1_PROT as INT4. Neither input was interrupt-enabled in the 37 stock runs described in the RF study. The following choices are for our guest.

| Source | Flag and enable bit | Vector | Priority | Subpriority |
|---|---:|---:|---:|---:|
| INT3 | 15 | 15 | 6 | 0 |
| INT4 | 19 | 19 | 6 | 1 |
| UART1 RX on CPU2 | 27 in bank 0 | 24 | 4 | 0 |
| UART2 RX on both | 9 in bank 1 | 32 | 4 | 0 |
| Core timer | 0 | 0 | 3 | 0 |

* INTCON controls polarity. IFS0 latches edges even when masked. IEC0, IPC3/4 and CP0 status determine delivery. The existing simulator vector spacing is 32 bytes. A simultaneous pair dispatches INT4 then INT3 before the timer. Each handler clears only its own flag. Multiple edges on one source before acknowledgement coalesce into a single pending bit.
* The external handler records cause, half-tick timestamp and count while keeping PA permission zero. The timer maintains inhibition and the clock. The foreground consumes pending events before normal supervision and performs ADC sampling, event history, settings, switching, LCD and serial work. LCD and bus transfers never run inside these three replacement CPU1 handlers. The analog trip continues to gate modeled bias even with IEC0 masked.
* Level checks remain for an input already asserted during initialization or rearming. A single asserted idle input holds the route. Both causes together or a fault with keying, forward power, TX or tuning latch FAULT. A pulse between polls can be logged even if both levels are high at the next sample.
* Each WATCH guest uses [dispatch.py](dispatch.py). It saves the interrupted MIPS context and CP0 Status, Cause and EPC at each level. Entry sets EXL. The assembly prologue establishes the requested IPL and opens nesting. ERET restores the suspended context. Only a strictly higher priority can preempt. Subpriority and then lower vector number break pending ties. The controller checks pending sources again on return. The original SPE execution path remains unchanged.
* RAM at 0x130 contains a four-word header and 16 records of 11 words. The linker asserts this layout. The WORK marker and foreground trampoline are private to the simulator.

## What happens when another interrupt arrives

| Arrival | Observed behaviour |
|---|---|
| Same source pending or inside its ISR before IFSCLR | One pending bit, one handler. The physical number of edges cannot be recovered. |
| Same source after IFSCLR and before ERET | Flag latches again. The next invocation waits for return. No recursive self-entry. |
| INT4 while INT3 runs at priority 6 | Waits even with higher subpriority. Temporarily raising INT4 to 7 in a test caused immediate nesting. |
| Higher priority during the EXL prologue | Waits for nesting to open. |
| Protection during UART reception inside the timer | Three active handlers. UART and timer resumed in reverse order and the STATUS reply completed. |
| More than 32 deliveries in one simulator step | Further flags remain pending. This host limit prevents a stuck interrupt from hanging a test. |

CPU1 has a 16-entry timestamp and mode queue per protection source. One producer per source avoids a shared read-and-clear flag. The consumer snapshots write indices. Later events remain available for another pass. The separate 16-record display history rolls over normally. A queue overrun latches FAULT and counts lost records separately. A burst of 36 acknowledged drive interrupts produced 16 records and 20 reported losses. No SWR event was invented.

## UART receive rings

[hal.c](hal.c) provides one 128-byte single-producer, single-consumer ring per enabled RX channel. CPU1 UART2 serves the dashboard. CPU2 UART2 serves CAT input 1 and UART1 serves input 2. Each ISR clears its own flag and copies at most 16 bytes, publishing the head after the data. The simulator presents remaining RX data again on the next sample. The foreground alone advances the tail. CPU2 parses up to eight bytes per channel per pass. CPU1 examines up to 24 bytes and normally returns after one frame. Foreground code stages output in separate transmit rings. The UART interrupt services RX first and TX second. See [serial timing and watchdog trials](SERIAL.md).

A full ring drops new bytes. The consumer detects the changed drop counter, flushes queued bytes, abandons its partial frame and sets BUS fault. CPU2 also clears the affected frequency. The simulator's upstream byte deque does not reproduce a physical UART FIFO or line rate. The 128-byte capacity describes guest RAM only.

Tests crossed the boundary four times with STATUS frames and checked independent patterns on both CAT inputs. Another test suspended timer delivery with a partial STATUS request, supplied 144 bytes, observed 128 queued and 16 dropped, then resumed. No reply was emitted from the broken frame.

## The 96 ms question

The [original 2022 PK2 trace](RF-PATH.md) showed a display-related event every 96 samples competing with a switching event. At offsets -96, 0 and +96 ms the original fixture observed late switching in three of 16 cases. This is a repeating phase sensitivity, not a fixed 96 ms execution time.

[phase_replay.py](phase_replay.py) uses the replacement pair, a fresh virtual EEPROM and an 8 W simulated drive. It changes 14.060 to 7.140 MHz under PTT, alternates STATUS and LCD requests every 4 ms for one second and releases PTT after 800 ms. The sample run used all 16 dwell offsets from -112 to +128 ms on 21_09_22_A_V3.pk2 and 08_06_26_A_V3.pk2, plus zero offset on the other 35 profiles.

| Measurement | 67 replacement trials |
|---|---|
| HOLD after frequency change | 2 ms in every case |
| Relay commands while keyed | 0 |
| First observed route command after release | 4.5 to 6.5 ms |
| OPERATE indication after release | 54 to 56 ms on the two swept profiles, up to 65 ms overall |
| Contact overlap or EEPROM revision change | 0 |
| Missed monitored service intervals | 0 |

The replacement defers the route until release and keeps the PA grant disabled. It avoided the observed race under this policy. This does not establish that preemption alone fixes the stock code or that a keyed switch would be safe.

The 0.5 ms foreground pass handles protection, SPI and serial processing. Normal routing and measurement run on a 1 ms deadline. Periodic display generation has a separate 100 ms deadline, with early redraws on changes. Each LCD flush writes at most 16 dirty characters after foreground work. A test interrupted a partial transfer and verified the completed LCD against guest memory. During menus, faults or tuning, the active tasks can differ from this replay.

### Timing limits

The plant advances in 0.5 ms steps. Timed UART operation divides these into four substeps for Count and interrupt arbitration. Intra-step inputs can be scheduled with dispatch.at at a known instruction outside a delay slot, or dispatch.after at the next translated block boundary. No event can be inferred from an unsampled physical pin. The simulator saves registers for the guest. The assembly depends on that service. A board implementation would need its own context handling.

The monitor records gaps between ELF function entries in simulated time. It can detect a skipped pass but cannot establish worst-case execution time. Optional dispatch.profile counts translated block lengths as an instruction estimate. Partial blocks, cache waits, peripheral latency and branch timing limit the estimate. Inspect dispatch.stats and dispatch.trace for counts, maximum nesting, interrupted PCs, overdue checks and saturation. See [test_nesting.py](test_nesting.py) for reproducible injections.

## Protection comparison

The 37 replacement profiles each ran twice. A sustained 2 ms drive event, one between-sample SWR pulse and one simultaneous pair produced four cause records in interrupt mode and one level record in polling mode per profile. These are software profiles, not physical board measurements.

In the graphical SPE-dash test the 1.5K Taurus profile received a simultaneous pair of pulses while keyed. Polling stayed in TX with no history. Interrupt delivery recorded both and entered FAULT. SPE-dash stayed online and showed input overdriving. That comparison is functional. Its TX and FAULT workloads differ.

The earlier benchmark before nesting and ring buffers used the June 2026 1.3K profile on DANIELWEE. Each row is the median speed over three 500 ms runs, alternating which mode ran first. The polling control masks INT3 and INT4 in the same firmware. Both modes retain level checks. A separate endurance run was active, so small differences are inconclusive.

| Workload | Polling speed | Interrupt speed | Recorded causes, polling / IRQ |
|---|---:|---:|---:|
| Idle | 0.747x | 0.709x | 0 / 0 |
| Twenty held events | 0.707x | 0.709x | 20 / 20 |
| LCD and STATUS traffic with short pulses | 0.577x | 0.526x | 0 / 20 |
| Both pins pulsed every slice | 0.702x | 0.531x | 0 / 2000 |

Traffic alternated LCD and STATUS requests every 4 ms and exercised DISPLAY every 20 ms. The storm began in FAULT on both sides so the same screen was displayed. Both traffic runs emitted 28,085 serial bytes and all 1,000 timer ticks completed in each trial. The ring overwrites old entries during the storm. The counters retain the total. The results show a capture benefit and measurable overhead at high event rates, not a throughput improvement. Simulator wall time includes emulation and host scheduling.

## Reproduce from c-lab

Use the existing lab environment and an empty OUT directory. The browser check requires the locally built SPE server, its LAB transport and the browser dependencies used by check_unified_ui.py. Close any other listener on the lab port first. No serial devices are used.

```text
python -c "from build import build; build(True)"
python -m unittest test_irq test_nesting test_interlocks
python phase_replay.py OUT/replay.csv --sample
python irq_bench.py OUT/profiles.csv --profiles
python irq_bench.py OUT/equal.csv
python check_unified_ui.py SERVER_EXE OUT irq
python check_unified_ui.py SERVER_EXE OUT poll
```

The polling option is a laboratory control. Use the standard unified launch for normal interrupt-assisted operation.
