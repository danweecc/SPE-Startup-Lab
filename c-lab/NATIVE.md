# Native interrupts on the replacement PIC32 pair

[Autonomous ATU, exciter power and cold starts](AUTO-ATU.md)

[Interrupts under load, watchdog recovery and original versus AUTO timing](COMBINED.md)

**Simulator only.** These tests run two replacement AUTO applications with 37 catalog profiles. The original applications are used separately for the panel comparison. No EEPROM allocation or hardware protection path is certified by these tests.

## What runs on each processor

[Assembly vectors](startup.S) save a [152-byte frame](irq_frame.inc) before assigning handler arguments or admitting higher priorities. Each frame includes the O32 argument area, 30 registers, HI/LO, EPC and Status. SP is recovered by unwinding the frame. The guest masks nesting during restoration. The [dispatcher](dispatch.py) models exception entry and ERET, checks the restored EPC and Status and resumes at EPC. AUTO no longer asks Unicorn to save or restore the register file for an IRQ. WATCH retains its original behaviour.

[74 processor probes](../hardware/reset-study/native_irq.csv) gave the same results for every profile.

| Measurement | CPU1 | CPU2 |
|---|---:|---:|
| Simultaneous handlers | 3 | 2 |
| Maximum observed stack use, bytes | 528 | 336 |
| Margin above offset 0x6640, bytes | 1,968 | 2,160 |
| Timer entry, instructions | 62 | 54 |
| ADC entry, instructions | 48 | 48 |
| UART2 entry, instructions | 51 | 51 |
| INT3 entry, instructions | 51 | — |

[The probe](native_irq.py) observes each interrupt before and after execution and compares all writable general registers including SP, plus HI and LO. On CPU1, UART2 preempts the timer and INT3 preempts UART2. A second assertion while the flag is still set coalesces. Reassertion after acknowledgement causes a second service. CPU2 defers equal-priority UART1 until UART2 returns. The CSV gives return order by vector number.

The three `*_to_handler` columns include waiting after an injected input. UART2 took 51 instructions on either processor. The first nested INT3 took 51, while a new INT3 immediately after acknowledgement took 172 because the previous service still had to unwind. The deferred UART1 took 160. These are specific injection points, not maximum response times. Repeated assertions of a single latched flag cannot be counted reliably.

The table’s instruction counts run from the first vector instruction to the first C handler instruction. They exclude waiting for eligibility, hardware entry, peripheral delays and the handler body. They cannot establish pin-to-response time. Stack use comes from the minimum observed SP during the probe, starting at offset 0x7000. Deeper combinations, arbitrary instruction boundaries and worst-case foreground stack depth remain unproven.

## Continuous acquisition

[ADC setup](local_board.h) uses automatic sampling, split buffers and an interrupt per complete group. See the [Microchip ADC reference](https://ww1.microchip.com/downloads/en/DeviceDoc/PIC32MX_FRM_Sect17_ADC_61104C.pdf#page=10). CPU1 scans AN0–5 and AN8. CPU2 scans AN0–2 and AN8. With the simulated clock and register values each channel takes 2 × 15 × (31 + 12) Count ticks. This gives 250.83 µs and 143.33 µs per group respectively at 36 MHz Count.

The ISR reads the inactive bank. The foreground checks the generation before publishing its copy. The [model](run.py) groups conversions within each simulation step and holds the external stimulus constant for that step. The normal 0.5 ms step cannot resolve shorter pulses. The foreground consumes the latest complete group, so peak capture is a separate problem. [Fault tests](../hardware/reset-study/irqfault.csv) include lost conversion progress, stuck I²C, missing storage, overlapping PTT and a stalled foreground.

## EEPROM recovery

[37 storage runs](../hardware/reset-study/native_storage.csv) read the complete supported settings and ATU payload through the simulated serial link, toggle one beep bit and change one ATU tuple, upload the modified image, then restore the original. CPU1 performs the I²C2 work in the foreground. Each run compared every byte outside the journal with the initial image. Each also restarted two independent snapshots, one after arming the journal and one after programming the last target, before clearing the marker. All 74 returned to baseline outside the journal.

Only the explicit disposable journal fixture provisions 0xC000–0xE8FF and stamps the guest identity to allow recovery. Normal AUTO starts write-protected. This fixture uses the full journal, volatile generations and fixed test identities. It does not establish that the region is unused on an amplifier. Interrupted individual page programs, arbitrary brownouts, independent CPU resets and restoration of the journal area itself remain outside this test.

## Switching and loss of a processor

[Both inputs on all profiles](../hardware/reset-study/irqloop.csv) produced the following observations relative to the first sample after PTT. With the [updated PTT schedule](../hardware/PROTECTION-TIMING.md#ptt-timing), transfer commands changed at 0.5–1 and 14.5 ms, RF1 went low at 28.5 ms, then the selected exciter was released at 33.5 ms. The firmware requests a 4 ms guard. The observed separation was 5 ms including scheduling and peer communication. With drive held after unkeying, transfer stayed put. Once quiet, the two return commands appeared at 5.5 and 19.5 ms. Each CSV transition records elapsed milliseconds / transfer bits / RF1 / inhibit mask. Mask 3 inhibits both exciters.

[296 stops](../hardware/reset-study/native_switch.csv) halted one processor 6, 21, 32 or 45 ms into keying. The other processor detected loss of the link within the 24 ms observation period in every case. A frozen CPU1 could leave RF1 low while CPU2 inhibited both exciters. A frozen CPU2 could leave an exciter released while CPU1 raised RF1. The column `both_released` means RF1 low and at least one exciter released at some point in the observation. The subsequent combined tests added drive and acknowledgement checks throughout pre-bias. Simultaneous processor failures still require testing. These are pin commands. They do not prove that RF ceased or that physical relays settled.

## Reproduce the tests

From c-lab with the normal development dependencies installed and Python assertions enabled, run

~~~powershell
$env:PYTHONPATH = "../simulator;../experiments;.tools;."
python -c "from build import build; build(watch=True,autonomous=True); build(watch=True,autonomous=True,page_test=True); build(watch=True); build(watch=True,strict=True)"
python -m unittest test_autonomous
python native_irq.py build/native_irq.csv
python autonomous.py build/irqloop.csv
python autonomous_faults.py build/irqfault.csv
python native_switch.py build/native_switch.csv
python native_storage.py build/native_storage.csv
~~~

## Compare with SPE-dash

From the repository root after building, run

~~~powershell
$env:PYTHONPATH = "simulator;experiments;c-lab/.tools;c-lab"
python panel.py --compare --profile 7
~~~

Choose AUTO for autonomous replacement code, WATCH for the supervised replacement or Original for a locally supplied catalogued package. Select **Load / reset** to start a fresh temporary session. Original takes its profile from the file. The 40 × 8 text preview represents custom tiles with a tilde. PTT works in all three paths. Counter input applies to AUTO and WATCH, and AN4 drive applies to AUTO only. The AUTO comparison bridge accepts UART traffic and ignores DTR and RTS changes. The AUTO comparison panel now derives voltage feedback from simulated supply pins and selector outputs.

Enable **Toggle SPE-dash LAB** and use [the isolated server setup](../docs/DASH-CHECK.md) with **LAB** on loopback port 17332. AUTO here names a firmware build. Never select automatic physical port discovery in SPE-dash. For a temporary AUTO-only service use `python panel.py --compare --headless --seconds 60`. The comparison test observed changing online status timestamps from the real SPE-dash server for all three modes using the June 2026 V3 PK2 profile. It covers communication only, without checking every dashboard control.
