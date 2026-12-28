# Running the two replacement processors without the application supervisor

[Historical baseline. See the current implementation and results](NATIVE.md)

**Offline only.** AUTO is a separate experimental build of the replacement applications. The graphical lab continues to use WATCH. The tests use no serial device, physical amplifier, original firmware package or persistent user workspace. Do not install these binaries on a board. In particular, the page-test image deliberately changes disposable memory.

[Operating sequences](../hardware/reset-study/autonomous.csv) · [Fault and storage results](../hardware/reset-study/autonomous-faults.csv) · [Earlier dependency audit](../hardware/SELF-CONTAINED.md) · [Original RF detector mapping](../hardware/RF-CHAIN.md)

## Run the test

Use the normal C lab environment with Zig, Unicorn and the simulator on the Python path. Run these commands in c-lab using Python with assertions enabled. The two CSV paths will be overwritten.

~~~powershell
$env:PYTHONPATH = "../simulator;../experiments;.tools;."
python -c "from build import build; build(watch=True,autonomous=True); build(watch=True,autonomous=True,page_test=True)"
python -m unittest test_autonomous
python autonomous.py build/operating.csv
python autonomous_faults.py build/faults.csv
~~~

The [pair harness](autonomous.py) creates a disposable settings image for each test. To examine one build interactively from Python, after compiling the two applications, use

~~~python
from autonomous import Pair
r = Pair(7)
r.advance(320)  # 160 ms
print(r.m.report(), r.p.report())
print(r.m.scan_log, r.p.scan_log)
print(r.wire.stats)
print(r.m.screen())
~~~

## Which decisions moved into firmware?

Both programs enter through the synthetic reset vector with A5-filled SRAM. The timer ISR increments a generation number. The [MIPS foreground loop](startup.S) consumes the latest generation, advances the ADC scan, runs the application, publishes queued serial output and services the watchdog. An interrupt during foreground work leaves the newer generation pending. Four delayed ticks coalesced into one pass in the scheduling test. A second resume without a new tick made no progress and did not feed the watchdog.

The emulator still supplies clock progression, interrupt entry and context preservation. It pauses on return to the idle loop and resumes at the saved PC. It no longer sets the work flag or jumps to a foreground or LCD entry point for these builds. No Unified object runs the pair. The guest uses the text display path. The graphical tile pump, graphical dashboard and native exception context management are separate work.

[CPU1 state](local_board.h) occupies 1,492 bytes of local SRAM beginning at 0xA0006040. The staging area, 64-byte journal buffer and state have distinct addresses. The linker reserves the space and the tests check 64 guard bytes above it. Existing C code still uses the WATCH field numbers through local accessors. These fields are zeroed and initialized by the guest. This preserves source compatibility and leaves some optional features without a producer. No host process writes those fields. The harness reads them for assertions and to choose simulated rail feedback. CPU2 diagnostic writes are discarded. The emulator rejects any CPU access to the old 4 KiB private page. Deliberate reads and writes on both processors verify the trap.

The emulator still stamps synthetic board identity and session information into the application images. CPU1 uses a deterministic session ID and a test route advertising antennas 1 and 2. The selected band and tuning settings come from the firmware's EEPROM code. Do not infer automatic hardware discovery, safe restart freshness or general SO2R antenna routing from this test.

## Operating test across all 37 profiles

The same two replacement applications ran with 13 standard 1.3K, 13 standard 1.5K, six 2K, four 1.5K Taurus and one 1K Taurus profiles. The earlier non-Taurus 1K is outside this PIC32 test. These are replacement tests with profile data, not new executions of SPE's 74 original applications.

Each input was tested separately. The harness generated 7.100 MHz counter pulses, tach edges and a UART key command. CPU1 selected its route and requested a rail level through the framed SPI link. A scripted CPU2 AN1 input reached the profile target. Both inputs reached virtual TX, returned to OPERATE after residual drive disappeared, keyed again and responded to an active-low drive trip. The physical permission words remained zero. All 74 sequences left the complete virtual EEPROM unchanged. Each CPU completed 96,570 foreground watchdog feeds in aggregate.

| Observed output | Time after first PTT sample |
|---|---:|
| K_OUT asserted on 0x21 GPA7 | 1.5 ms |
| KIN asserted on RD6 | 15.5 ms |
| CPU2 released the selected radio | 30.5 ms |
| CPU1 RF1 went low | 31.0 ms |

The observation interval is 0.5 ms. Times begin at the first sample after each stimulus. Neither the interval nor these values establish physical timing. In particular the selected radio was released one sample before RF1 went low. Validate that ordering against bias recovery and actual drive onset before relying on it. The transfer state uses a 14 ms millisecond-counter guard and estimates completion from elapsed time. No physical contact sensor is available. [HAL](hal.c) keeps the seven inductor bits separate from K_OUT, uses RD7 for the input and disconnects both RG0/RG1 ALC selectors during a change.

After PTT release the simulated drive stayed high for 50 ms. CPU2 inhibited both radios, RF1 went high and neither transfer command moved in all 74 cases. After drive removal KIN dropped at 9.5–10.5 ms and K_OUT at 23.5–24.5 ms. A separate comparator test had zero analog drive. RF1 was high on the first sample, both inhibits were asserted at 0.5 ms, KIN dropped at 1 ms and K_OUT at 14.5 ms. This last test does not demonstrate that real RF has ceased.

In the CSV each event is elapsed milliseconds / transfer bits / RF1 level / inhibit mask. Transfer bit 0 represents K_OUT and bit 1 represents KIN. Mask 3 inhibits both. The four event groups have independent time origins. The comparator case starts from the second keyed state.

## Sensor and storage boundaries

The guest polls completion of one scheduled ADC conversion at a time. CPU1 scans AN2, AN3, AN4, AN0, AN1, AN5 and AN8. CPU2 scans AN1, AN2, AN0 and AN8. The model rejects digital pins and overlapping requests. CPU2 reports voltage and current over SPI, replacing CPU1 conversions on digital AN6/7. AN4 contributes to the drive-present decision. The simulated conversion delay of 512 Count ticks is a test parameter. At one channel per 0.5 ms, a complete CPU1 scan takes 3.5 ms and CPU2 takes 2 ms. This is too coarse to claim faithful peak detection. Physical calibration and short transient capture remain open.

The [I²C2 driver](mx_storage.h) reads the profile and settings through peripheral transactions. The [memory model](mx_eeprom.py) implements four 32 KiB devices, 64-byte pages, busy NACKs, STOP-triggered programming and a 5 ms write interval. The normal pair forbids writes. The independent 1page test build reads, complements, writes, polls, verifies, restores and rechecks one page at offset 0x7000 per synthetic device. All 37 images returned byte for byte to their starting contents after 296 page programs and 2,664 busy NACKs. This is a driver exercise. It does not establish that those addresses are unused on any real device. The 128 KiB bus window is compared within the larger legacy 256 KiB backing image.

The journal adapter maps virtual scratch requests into the candidate internal reservation, but ordinary restore stays disabled. There is no production recovery or provisioning path. The harness does not model I²C bit time, bus arbitration or a complete interrupted restore. The driver's bounded waits still need to be split into timed bus events before making latency claims.

[Fault tests](autonomous_faults.py) also covered absent EEPROM, a stuck bus, CPU1 and CPU2 conversion stalls, overlapping PTT in standby and stopped CPU2 foreground with 40 continuing timer interrupts. CPU1 detected loss of the peer. These are independent tests. No claim about recovering a powered or keyed board follows from them.

## Remaining work

1. Replace the remaining numbered application fields with typed owners. Derive both advertised routes from validated configuration. Replace fixed session seeds before restart testing.
2. Implement native exception save and restore, boot configuration, independent reset recovery and a verified stack bound. Test real-time SPI and I²C timing under concurrent serial and LCD load.
3. Compare RF1, both inhibit lines, ALC and transfer commands with matched original operating states. Include short drive pulses and both processors failing during TX.
4. Validate ADC conversion scheduling, peak response and calibration under changing loads. Confirm the smaller-board routing and the differences in CPU2 auxiliary inputs.
5. Complete and interrupt full configuration and ATU transactions with the local page driver. Confirm the journal reservation independently, plus reversible return to original firmware, before any hardware consideration.
