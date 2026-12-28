# Independent PIC32 watchdog recovery

[CPU2 hang tests, framed SPI2 and guest watchdog lockout](CPU2-HANG.md)

**No application-level watchdog service was observed in the 74 original applications.** The configuration words and resident bootloaders are absent from the recovered application images. We cannot determine the installed watchdog enable state or timeout from the packages alone.

The replacement pair has an optional independent watchdog experiment. It restarts a stalled processor into an inhibited fault state while its peer keeps executing. It never automatically resumes transmission. All results here are offline. They are unsuitable as physical protection timings.

## What was measured in stock code

The [application audit](../experiments/watchdog37.py) verifies the private package hashes, loads both applications and runs each pair for 8.3 simulated seconds. The fixture seeds RCON.WDTO and WDTCON.ON as register values. It applies an OPERATE contact at 3.5 s, PTT at 4 s, releases PTT at 4.25 s and applies OFF at 4.5 s. These are stimuli. A startup notice or application state can prevent acceptance. The harness does not force TX or wait for a complete shutdown. No watchdog actually expires in this probe.

| Evidence | Observed across all 74 applications |
|---|---|
| WDTCON, CLR, SET and INV | Zero reads and zero writes |
| RCON and aliases | Zero accesses |
| RSWRST and aliases | Zero accesses in the exercise. A separate [update handler replay](CPU2-RESTART.md) reaches local software reset in both processors. |
| Static constant-address candidates for WDTCON, RCON and DEVCFG1 | None from the limited constant propagation scan |
| SPI2 | Every CPU issued transfers during the observation interval |
| Startup accesses to RAM 0x80–0x93 | Five word writes per CPU |

[All processor records](p0-study/watchdog-audit.csv) · [Earlier POR and WDTO startup comparison](p0-study/boot-controls.csv) · [Package boundaries](../docs/FLASH.md)

The instruction scan tracks simple constant bases and offsets. It cannot exclude arbitrary indirect addresses, unexecuted branches or code outside the application. With an always-on short timeout and no clearing mechanism, a running CPU would eventually reset. Disabled or long-period watchdogs are plausible explanations. No installed configuration can be inferred with certainty.

### Register interpretation

The [PIC32MX3xx/4xx data sheet](https://ww1.microchip.com/downloads/en/devicedoc/61143h.pdf#page=69) and [Microchip watchdog reference](https://ww1.microchip.com/downloads/en/DeviceDoc/PIC32MX_FRM_Sect09_WD_PwrUp_Timers_61114C.pdf#page=9) distinguish these controls.

| Location | Role |
|---|---|
| DEVCFG1 bit 23, FWDTEN | Hardware enable policy. When disabled in configuration, software can still enable the timer. |
| DEVCFG1 bits 20..16, FWDTPS | Watchdog postscaler |
| WDTCON at BF800000 | ON bit 15 and WDTCLR bit 0. Writing bit 0 through SET at BF800008 clears the timer. |
| RCON at BF80F600 | WDTO bit 4 marks a watchdog event. SWR bit 6 identifies software reset. |

The experiment covers an awake processor. Sleep and idle have different wake semantics. Application reset flags can be changed by a loader or persist until software clears them.

## RAM across restart

The [second probe](../experiments/retention37.py) seeds the 20-byte handoff region with 0xA5 and RCON.SWR, then observes its first five milliseconds. All 74 stock applications wrote all five addresses from **0x9D0010B8**, at application entry or within the first 0.5 ms slice. The contents need not all be zero. See [per-CPU trace](p0-study/retention.csv).

This proves that entering either stock application destroys our record. It says nothing definitive about the resident loader that ran before the application. Our own [linker script](../c-lab/lab.ld) keeps that area outside normal startup clearing. The [software reset experiment](PIC32-WARM-RESET.md) models preservation explicitly. With SWR present, a missing or corrupt record causes FAULT. Losing both the record and the reset flags can make warm startup indistinguishable from a cold start. The watchdog path discards the handoff and latches a fault on WDTO.

## Which circuit holds logic power?

The [2011 2K-FA schematic](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf) shows the following path on CPU1 sheets 16, 18 and 19.

```text
U1 RB15 pin 44 (PMALL) ────────────────► U9 G pin 11
U1 RE2 pin 98 (PMD2) ─────────────────► U9 D2 pin 7
                                           │
                                     U9 Q2 pin 6
                                           │ ON_ALIM
                                   U13 pin 13 → pin 7
                                           │
                                          D20
                                           │
front ON via D21 ─────────────────────► WAKE_UP_ALIM ◄── remote path
                                           │
                                 logic supply path via K4
```

U9 is a powered 74HCT373 with output enable tied low. Its [device truth table](https://assets.nexperia.com/documents/data-sheet/74HC_HCT373.pdf) establishes that G low holds the last value and G high passes the input. The slash on the drawing's /PMALL label does not change the latch truth table. No independent reset input clears U9. U13 is a 74HCT244 with both enables grounded. CPU2 reset by itself need not disturb U9.

| Condition while logic power is present | Consequence |
|---|---|
| G stays low throughout CPU1 reset | Previously latched high Q2 can sustain the local wake request |
| G goes high while D2 is low | Q2 can drop. D20 no longer sustains wake. |
| G or D2 floats | The output cannot be predicted reliably from these sheets |
| Front ON or a remote source remains asserted | A separate path can hold wake even if Q2 drops |

**All 37 original CPU1s started with PMP address FA**, bit 2 low, at 0.5 ms in this fixture. The first high bit 2 appeared at 1,024–1,246.5 ms from application entry. A previously held latch alone would not bridge this interval if the low address is captured and no independent hold exists. We have not measured K4 dropout, auxiliary rail decay, pulls, loader traffic or wake circuitry on other boards. See [remote sources](SUPPLY.md).

The replacement checks its first and subsequent PMP transactions after each tested software reset for bit 2 high. This covers program-driven bus activity. An unpowered latch or a transient at G before guest code runs remains outside that check.

## SPI2 final acknowledgement

The stock pair uses framed 32-bit SPI2. CPU2 supplies the clock. The earlier replacement setup left the CPU1 width at its reset setting even though virtual queues passed whole words. The new WATCH CPU1 and strict CPU2 configuration uses the [observed control words](RESET-SEQUENCE.md#framed-spi2) C0008A00 and 80008A20 respectively. The strict master retains the lab divider 8 by default.

At a modeled 36 MHz peripheral clock, one leading clock plus 32 data clocks takes 66 × (BRG + 1) peripheral ticks. These are model calculations based on the [Microchip SPI reference](https://ww1.microchip.com/downloads/en/DeviceDoc/PIC32MX_FRM_Sect23_SerialInterface_61106D.pdf#page=33), not measured wiring speeds.

| BRG | Scenario | SCK | Frame budget |
|---:|---|---:|---:|
| 0 | 36 original profiles | 18 MHz | 1.83 µs |
| 8 | Replacement default | 2 MHz | 16.5 µs |
| 124 | May 2011 2K | 144 kHz | 229.17 µs |

The [final frame model](../c-lab/mx_reset.py) delays the echo until all modeled clocks have elapsed. Only this final transfer has the new clock budget. Other replacement messages still use virtual word queues. The integrated rig delivers complete words on 0.5 ms boundaries. An isolated test checks one tick before completion and the exact final tick for each rate.

CPU2 checks SPIBUSY clear and SPITBE set after the 1 ms hold. Continued busy for another 3 ms faults the sender. CPU1 independently requires the matching response within 8 ms. The SPI2 status bits are documented on [data sheet page 61](https://ww1.microchip.com/downloads/en/devicedoc/61143h.pdf#page=61). A finished local shift cannot prove that CPU1 received the echo.

[185 framed restart trials](p0-study/framed-restart.csv) ran with a 32 ms watchdog on each core. All 37 pairs completed two normal restarts with the original profile's divider and then the lab divider. All held the supply request high during observed replacement PMP cycles. Each profile also exercised a missing commit, lost echo, late PTT and stuck SPIBUSY. The stuck case reset neither core and ended in FAULT. Lost echo reset CPU2 alone and late PTT reset CPU1 alone. Neither failure automatically restored operation.

## Independent watchdog recovery

The replacement lab can arm a separate deadline on each virtual CPU. The [foreground epilogue](../c-lab/startup.S) calls [watchdog_progress](../c-lab/hal.c) after foreground and transmit publication return. It writes WDTCONSET bit 0 only when the timer is enabled. The timer ISR does not clear it. A dead foreground can therefore expire even when interrupts continue. The default remains the existing 5 ms dispatcher diagnostic. The optional awake-mode watchdog uses simulated wall time and bypasses that diagnostic. It assumes an enabled timer after initial guest bootstrap, not actual oscillator tolerance, protected fuse programming or a loader watchdog.

A timeout restarts only the expired core, presents WDTO at application entry and leaves the other core executing. The [C reset handler](../c-lab/mx_reset.h) sets fault bit 0x80. A functioning fault loop continues servicing the timer. The earlier lab stopped on a second timeout. The [current firmware lockout](CPU2-HANG.md#repeated-watchdog-lockout) now records repeated failures in retained RAM. The simulator still stops on unsupported recovery conditions. A persistent boot failure still requires an independently validated physical lockout. A watchdog measures progress through the foreground, not correctness of every task.

[148 TX hang trials](p0-study/independent-watchdogs.csv) began with a modeled transmitting PA. Each of the 37 profiles ran a foreground stall and a complete execution halt on each processor. CPU1 and CPU2 timed out independently at 32 ms. The 63 timer interrupts in the stalled-foreground case and zero in the halted case distinguish the two injections.

| Hung processor | First modeled zero RF | First both inhibits asserted | Restarted | Final state |
|---|---:|---:|---|---|
| CPU1 | 9.5 ms | 9.0 ms | CPU1 only | FAULT |
| CPU2 | 7.5 ms | 32.0 ms | CPU2 only | FAULT |

The CPU2 case leaves a **24.5 ms gap** between zero modeled output and both transmitter inhibits. The radio could still be driving the input. Do not use the PA model's zero reading as authority for switching contacts. Neither line states at reset nor real RF extinction were measured. The identical timings reflect common replacement code and fixtures, not 37 measurements on physical amplifiers.

All 148 retained their full virtual EEPROM images. Additional [profile 7 checks](../c-lab/test_local_watchdog.py) covered simultaneous timeouts, a second failure, manual reset, and a CPU1 halt with a pending ATU target page. The interrupted transaction restored the previous image. The fault policy requires inspection and a deliberate reset before returning to normal service.

## Reproduction

Use the [replacement setup](../c-lab/COOPERATIVE-POWER.md) from c-lab. Choose a fresh virtual workspace. The selected 32 ms value is experimental. Other simulator choices are 16, 64 and 128 ms.

```powershell
python unified.py watchdog-demo.db --new 7 --write --strict-peer --software-reset --watchdog-ms 32 --graphics
```

With the guests built, run these offline checks in the configured lab environment.

```powershell
python -m unittest test_local_watchdog test_mx_reset
python wdt_matrix.py independent-watchdogs.csv
python reset_matrix.py framed-restart.csv
```

For the original images, set $firmware to the local private library. Use the simulator modules on PYTHONPATH and the Python backend so that the register hooks execute.

```powershell
$env:SPE_FAST = "python"
python ../experiments/watchdog37.py $firmware watchdog-audit.csv
python ../experiments/retention37.py $firmware retention.csv
```

No connected amplifier, physical serial port, programmer or bootloader image is required. The non-Taurus 1K-FA is outside this PIC32 study.
