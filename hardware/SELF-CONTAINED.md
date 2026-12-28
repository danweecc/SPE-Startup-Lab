# What still requires Startup Lab?

This baseline describes the original WATCH target at commit cd95214. See the [autonomous target](../c-lab/AUTONOMOUS.md) for the subsequent foreground, storage and signal tests.

**The two WATCH applications run together in simulation. Neither is installable.** The strict pair can now reach its first idle loop without accessing private test memory. CPU1 immediately needs that memory when scheduled. The idle loop does no useful foreground work by itself. No test here authorizes RF or writing either processor.

[By build](reset-study/summary.csv) · [Reset probes](reset-study/isolated.csv) · [Private words](reset-study/mailbox.csv) · [Source sites](reset-study/sources.csv) · [Resource comparisons](reset-study/resources.csv) · [Signal snapshots](reset-study/signals.csv)

## Where autonomy ends

The [isolated probe](../c-lab/cold_probe.py) creates each CPU separately, with no Unified supervisor, partner or application-level host commands. It fills all 32 KiB SRAM with 55, AA or FF hex and dirties six configuration locations before instruction one. For all 37 profiles and both processors, all 222 resets reached idle without a private read or write. The timer compare, fault and permission fields, RF1 latch, CPU2 inhibit latches, workspace clearing and selected register values are checked. The simulator supplies a synthetic four-instruction jump at 0xBFC00000 to 0x9D001000. It still supplies the clock and reset environment. No vendor loader, configuration words or oscillator startup ran.

| Boundary | CPU1 | CPU2 strict |
|---|---:|---:|
| Private slots read / written during reset through first idle | 0 / 0 | 0 / 0 |
| First isolated 0.5 ms step, blank external storage | 14 / 7 | 0 / 5 |
| Per profile, integrated scenario | 73–74 / 64 | 0 / 10 |
| Host writes to distinct private slots via tracked put calls | 106 | 0 |

CPU1 first reads slots 4, 7, 8, 38, 42, 48, 53, 59, 61, 63, 139, 950, 968 and 1015. These include the application enable and mode controls, settings and command state, board test switches and supervisor options. Some reads retrieve earlier guest output. A read count does not count independent physical inputs. The source table uses preprocessed WATCH CPU1 and strict CPU2 translation units. It includes constant-false branches, header code, variable indices and unused functions. The linked strict CPU2 has no sim_read symbol. The simulator also traps a read of any private word. Its remaining private stores are diagnostic outputs and must be redirected to RAM or removed. The ordinary non-strict CPU2 still supports the older fixture.

## Changes in this pass

* [Reset code](../c-lab/startup.S) preloads CPU1 RF1 before setting its direction and clearing RAM. It clears BSS, panel, staging and tile workspace without clearing the handoff or watchdog records. Both WATCH cores now use the synthetic vector and input TRIS defaults. The longer initialization has a separate instruction budget. The normal foreground limit is unchanged.
* [CPU1 HAL](../c-lab/hal.c) establishes I²C1/2 baud registers 0x12/0x2E, deselects the pot before enabling SPI1 with BRG 4 and control 0x8520, sets ADC port configuration 0xFEC0 and timing 0x1F02, and initializes PMP to 0x8F20, 0x2D3 and address enable 1. All 37 originals wrote these values. The supply routine previously programmed SPI1 a second time with BRG 8 and 0x8420. The display tile service still uses its deliberately different 0x2E3 timing. Expander direction setup no longer consults the private relay-monitor switch.
* [Strict CPU2](../c-lab/board_probe.c) excludes the dormant probe and test-only HAL paths. A remaining compiled call to sim_read now fails at link time. This protects against unexercised dependencies that a successful dynamic test could miss.

## What the differential test established

[Trace harness](../c-lab/io_coverage.py) runs all 37 original pairs and the matching replacement profiles on disposable storage. It compares boot, 14.050 MHz CAT, antenna, OPERATE, PTT, drive trip and release. Replacement uses A5-filled RAM, a virtual PA, independent peer sensors, a counter stimulus, framed SPI and a 32 ms watchdog. All profiles reached STANDBY, OPERATE, simulated TX and FAULT without a restart. Both permission fields stayed zero. No physical amplifier participated.

The 3,108 comparisons cover 14 command fields at six phase ends on each profile. They sample latches, expander words and last observed pot bytes. An absent latch defaults to zero, a missing pot to None. An equal zero cannot establish that a pin is driven. The original and replacement can be in different states under the same stimulus. In particular the original RF1 latch stayed high at the PTT sample on every profile while the replacement lowered it. CPU2 RF0 was opposite on all 37. Treat these as a reason to match operating states before comparing timings.

A separate [verified keyed original checkpoint](p0-study/exciter-hang.csv) helps interpret the zeros. On input 1 at time zero of the live branch, all 37 originals had RF1 low, KIN and K_OUT high and RG1:RG0 equal to binary 10. At the replacement PTT sample RF1 was low but the recorded RD6, expander 0x21 bit 7 and RG1:RG0 values were all zero. The optional [transfer model](../c-lab/relay_lock.c) uses private words 936–939 and was disabled for the coverage scenario. A virtual TX state does not demonstrate the corresponding relay or ALC commands. These independent fixtures cannot establish a switching delay or a contact position.

P1 endpoint values agreed on all profiles including six with no value. P0 differed on 29 of 37 at the PTT sample. The profile 08_06_26_A_V3.pk2 gave 51 versus 52. Check temperature, band, session and calibration before attributing a difference to the calculation. CPU1 shared 46–48 register/direction signatures with stock and CPU2 shared 43–46. These figures measure coverage, not completion.

The ADC trace exposes a specific simulator shortcut. On all 37 CPU1 profiles, AN2–5 appeared on both sides, AN0/1/8 only on stock and AN6/7 only on the replacement. The stock port mask 0xFEC0 has bits 6 and 7 set. The model still accepts reads from those two channels despite the digital selection. This is an unresolved sensor mapping error. For CPU2, AN8 was shared in six cases and stock-only in 31. AN3–5 were stock-only in six. Do not change the pin mask to hide the discrepancy.

The preprocessed inventory includes 480 reads and 200 output sites on CPU1, 17 and 16 on strict CPU2. The latter 17 reads disappear during compilation. The dynamic table covers the integrated scenario only. Optional service, tuning, backup, restart and fault branches can use other slots. Host provisioning, direct RAM writes, emulated device behavior and scheduler intervention are outside the mailbox counts.

## Remaining dependencies and readiness gates

Keep each item open until its independent evidence exists. Use the [previous audit](PERIPHERAL-AUDIT.md) for historical comparison only.

- [ ] **Both processors, execution.** Replace [host dispatch](../c-lab/dispatch.py) which sets PC to 0x9D001124, pumps the LCD, saves registers and schedules nested interrupts. Implement a real foreground loop, exception context, vector spacing, priorities and stack bounds. Test without PC injection, including stalls and interrupt storms. Verify PLL, PBCLK, write protection, reset causes, WDT setup and brownout behavior independently of host timing.
- [ ] **Both processors, identity and startup.** Replace [CPU1](../c-lab/settings.py) and [CPU2](../c-lab/strict_peer.py) program-image stamping, random session IDs and host activation. Validate board revision, pin direction, supply polarity and calibration before accepting a peer. Test missing or conflicting identity, staggered startup and reset while keyed. Verify the actual loader preserves retained RAM. See [reset study](PIC32-WARM-RESET.md).
- [ ] **CPU1, state ownership.** Move private scratch, SPI snapshots, selected input, menu state, settings revision, power, tune and reset requests into a typed guest state. Remove [host changes](../c-lab/unified.py) to report RAM and private words. Prioritize unified.c, standby.c and watch.c. Keep test stimulus at peripheral boundaries. Reject missing measurements instead of defaulting to quiet.
- [ ] **CPU1, detector and counter.** Replace immediate ADC reads after SAMP with completion, acquisition and timeout checks. Validate AN0–8 assignments and scaling per model, comparator paths, RF quiet sensing, counter gate, rollover and CAT disagreement. The existing RD0/T4 gate uses a profile multiplier. PR4 writes differ from stock. Keep simulated loads, heat and detector noise outside the application.
- [ ] **CPU1, relay and drive path.** Map the transfer and ALC decisions to verified output latches and directions per revision. Confirm expander polarity and ordering, RA7, P0/P1 calibration, chip select hold through SPI completion, independent inhibition and loss of peer. Compare matched keyed transitions plus faults with [original evidence](CPU2-HANG.md). Never infer mechanical feedback from a command.
- [ ] **CPU1, durable state.** Replace [page port](../c-lab/page_bus.py) RAM 0x6000 transfers and slots 137–150 with bounded I²C operations, ACK polling, error handling and readback. Load persistent data before the first application access. Remove host menu installation, edit staging and transaction commits. Confirm device geometry, unused journal space, rollback, calibration and ATU preservation for every revision. Exercise power loss at every page boundary.
- [ ] **CPU1, user interface.** Replace remote test keys, display pump and host options with matrix scans, bounded PMP busy handling, LED latch and buzzer scheduling. Validate ON_ALIM through reset, standby, shutdown and restart. Establish UART2 mode, baud and transport for each board.
- [ ] **CPU2, supervision and CAT.** Validate both UART rates, tach capture, OC fan controls, supply alarm polarity, contact and voltage feedback, ADC completion, RF0 and RG0/RG1 timing. Remove diagnostic writes after migrating host consumers. Test both PTT lines, stale SPI, lost CAT and thermal trips without host grants.
- [ ] **Pair and recovery.** Prove SPI clock ownership, overflow, freshness, independent watchdog expiry, power cycling and passive output levels during reset. Confirm restorable backups of both processors, loader, configuration and EEPROM plus a proven independent recovery route before reconsidering hardware. There is no spare board. Keep physical permits disabled.

## Reproduce offline

From c-lab with the local compiler and simulator dependencies installed, set $firmware to the private 37-package tree. Use normal Python with assertions enabled. Unset AUDIT_REUSE and AUDIT_BUILT for a fresh comparison.

~~~powershell
$env:PYTHONPATH = "../simulator;../experiments;.tools;."
$env:SPE_FAST = "native"
$env:SPE_LCD_MODULE = "LT-24064A1-603"
$env:AUDIT_FULL = "1"
$env:AUDIT_BOARD = "1"
$env:AUDIT_RESET = "1"
python io_coverage.py $firmware build/reset.json build/reset.csv
python reset_report.py build/reset.csv build/reset-results
python cold_probe.py build/reset-results/isolated.csv
~~~

The isolated test needs only the WATCH and strict WATCH builds. The local registers.csv contains the large raw coverage table. The checked-in subset excludes original firmware and generated executable files.
