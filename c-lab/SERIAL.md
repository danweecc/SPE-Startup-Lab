# UART transmit rings and timing experiments

[Interrupt controller](INTERRUPTS.md) | [Unified pair](UNIFIED.md) | [RF study](RF-PATH.md)

Only the replacement WATCH pair implements these experiments. The guest images depend on virtual registers and simulator context saves. Do not flash them. The tests use disposable virtual EEPROM and loopback LAB connections. All timings below use simulated time.

## Transmit path

| Guest | Channel | RX bytes | TX bytes | Timed test rate |
|---|---|---:|---:|---:|
| CPU1 | UART2 dashboard | 128 | 2048 | 115200 |
| CPU2 | UART2 CAT input 1 | 128 | 128 | 19200 |
| CPU2 | UART1 CAT input 2 | 128 | 128 | 19200 |

The foreground producer in [hal.c](hal.c) writes only into free space beyond the published head. The tail belongs to the interrupt consumer. A single aligned store publishes a completed batch before enabling and requesting TX service. A full queue rejects the entire unpublished batch and raises BUS fault. Older published bytes continue draining. An action already taken by the command parser is not rolled back if its reply cannot be queued.

The shared vector checks enabled flags and handles at most 16 received and 16 transmitted bytes per visit. It checks transmit space before every write and disables the TX interrupt when empty. Protection can preempt either direction. No display transfer, packet formatting or waiting for space occurs inside the handler. The 0x99 table export builds three rows per pass and publishes only after all four passes. This avoids a foreground instruction-budget failure observed with single-pass formatting. It is a live table, without a separate atomic measurement snapshot.

## Clock and watchdog

Zero baud keeps the usual accelerated LAB link. Set r.m.dispatch.baud[1] to 115200 and r.p.dispatch.baud to [19200, 19200] for timed operation. The dashboard send method then feeds a timed input queue. CAT tests append to r.p.dispatch.incoming[channel]. Direct writes to guest rx queues inject already received bytes.

[Dispatch](dispatch.py) advances Count and arbitrates interrupts every 125 microseconds on a timed core. Fractional credits use ten bits per octet and a 36 MHz Count clock. Unused whole credits expire each substep. This is a rate model with quantized arrivals. It omits physical UART FIFO thresholds, cable errors and USB packet scheduling. The other core and plant meet at 0.5 ms boundaries. Optional dispatch.profile() reports peak translated instruction counts by vector and foreground per host step. These estimates cannot establish silicon execution time.

Each simulated processor has an independent foreground completion watchdog. Five simulated milliseconds without completion latch a BUS fault, clear permission and force the combined mode to FAULT. A resumed foreground cannot clear it. Reset the simulated pair to recover. Tests suspend each foreground separately while ten timer interrupts still run. The host must keep advancing virtual time. A hung host or an instruction-budget exception is outside this model. This is a simulator guard, not an emulation of the PIC32 watchdog reset circuit.

## Results

* The graphical LAB test used the Taurus profile with a real local SPE-dash server. The dashboard completed tuning, entered virtual TX and reported the injected alarm. The two CAT readings were 14.050 and 7.140 MHz. Only the selected input sent polls. Neither watchdog expired.
* A separate 30-second 08_06_26_A_V3.pk2 replay alternated 371-byte LCD and 76-byte STATUS replies every 20 ms. All 1,500 replies passed framing and checksum checks. The 335,250 bytes represent 97.0% of a 115200 baud 8N1 line over the request interval. A 45 ms drain window followed. CPU1 peaked at 371 queued bytes. Both radios supplied FA frequency frames every 10 ms. The selected input changed every 500 ms. Each CAT port sent 180 bytes of IF requests. There were 649 seeded protection pulses, no TX rejects, no watchdog trips and no EEPROM revisions.
* In a separate one-second trial an SWR pulse interrupted tuning under the same serial load. All 50 replies validated and the pair entered FAULT.
* A deliberately overloaded 9600 baud transmitter accepted five LCD replies and rejected the sixth. After draining, the five complete frames validated. A separate test preempted a TX interrupt with INT3 and verified the resumed frame.

## Keyed switching is experimental

The default still requires PTT release. The offline fixture sets r.quiet_switch only for the experiment. Virtual register 128 communicates ten consecutive 0.5 ms observations in HOLD with PTT asserted, the bridge enabled, zero external drive, no forward ADC signal, zero PA output and residual power at or below the model threshold. A short quiet interval followed by renewed drive resets qualification. Qualification only relaxes the routing PTT check. It grants no PA permission.

On 37 profiles the fixture changed from 14.060 to 7.140 MHz while keyed. It removed drive at 40 ms, restored it at 43 ms and removed it again at 50 ms. The first observed command was at 58.5 ms. All 37 settled with no measured overlap and remained in HOLD. These trials share one plant model.

**The adverse control produced an overlap.** Restoring the 8 W source while a contact was moving caused one observed overlap and FAULT. The monitor conservatively includes the external drive while keyed. It cannot prove the actual power at each contact. The fault cannot undo motion already in progress. A quiet interval provides no guarantee that the radio will remain silent. Keep release-before-switch as the normal policy.

## Reproduce

From c-lab with the existing development dependencies and an empty output directory named OUT, run

~~~text
python -c "from build import build;build(True)"
python -m unittest test_irq test_nesting test_serial
python serial_stress.py OUT/serial.csv
python -c "from serial_stress import trial;print(trial((7,'stream',30000)))"
python check_unified_ui.py SERVER_EXE OUT serial
~~~

The last command needs the locally built SPE-dash server, Playwright and Edge. The other trials are independent of the GUI. The rebound case must detect the adverse overlap to pass. No vendor firmware package or physical serial connection is required.
