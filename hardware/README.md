# SPE Expert hardware reference

[CPU2 reset indications, RF inputs and early CPU1 latch initialization](reset-inputs/README.md)

[CPU2 transmit permission expiry and K3 reset tests](release-expiry/README.md)

[K3 and K15 driver circuits, reset tests and timing estimates](coil-study/README.md)

[Closed-loop protection, low-level SWR detection and recovery](BIAS-LOOP.md)

[Repeated overdrive, bias recovery, IC5 and timed peripheral tests](DRIVE-BURSTS.md)

[38-profile RA14 to RF1 traces, analog bias path and peripheral trials](DRIVE-RESPONSE.md)

[CPU1 reset and relay retention](reset-retention/README.md) · [Stock reset trace](reset-retention/stock.csv) · [Interrupted update results](reset-retention/update.csv)

## How to interpret the results

**Startup Lab is a firmware test environment.** The hardware models are theoretical reconstructions based on available schematics, component data and the way the original firmware uses each peripheral. We have not qualified the models by testing them against physical amplifiers. Individual observations from owners help us choose assumptions, but they do not establish accuracy across bands, power levels, hardware revisions or operating conditions.

| Evidence | What it tells us | What remains unverified |
|---|---|---|
| A comparison constant in a firmware image | The value that the code checks on that path | The actual power, SWR or temperature that produces that value at the sensor |
| A simulated fault input | How the firmware responds and when it issues an inhibit command in the simulation | The physical trip point, detector delay and time until RF disappears |
| A relay or fan command | Which output the code selects and in what order | Contact settling, airflow and heatsink temperature on a real unit |

Use these results to compare firmware revisions, reproduce state transitions and test fault handling under identical simulated conditions. Treat displayed levels and thresholds as indicative. Do not use them for equipment calibration, component ratings or safe operating limits. A passing simulation does not qualify replacement firmware for installation.

[Simulator fidelity audit](FIDELITY.md) compares stock peripheral access, host assistance and replacement firmware dependencies. See [the generated report](fidelity/README.md) for per-profile results and unobserved registers.

## Hardware investigations

**[Manual ATU SAVE persisted stale L/C values on 13 builds](STALE-SAVE.md).** Correctly seeding the 1K Taurus record adds one case to the earlier 12. Cold boots confirmed the overwrite. The matched automatic search produced the same result in both timing cases.

[80 and 250 ms switching, lost ATU requests, queue capacity and 2K filter model](SWITCH-PERIOD.md)

[CPU1 lost band request, filter response and replacement readback](FILTER-REQUEST.md)

[Retained destinations and stale filter selection](DESTINATION.md)

[RF isolation, detector loss and relay groups](ISOLATION.md)

[RF pickup mode, expired requests and the limits of silence detection](NO-ACK.md)

[Replacement first-edge capture and 37-build validation](FIRST-EDGE.md)

[IC1 interrupt load, burst timing and the RF diagnostics panel](IC1-LOAD.md)

[IC1 activity, Timer4 timing and CPU1 diagnostic telemetry](IC1-ACTIVITY.md)

[Shared input pickup and 37-build counter study](INPUT-SENSING.md)

[Switching requirements, synchronized traces and detector blind spots](SWITCHING-QUALIFICATION.md)

[Stock switching, replacement deadlines and simulated exciter faults](RF-QUALIFICATION.md)

[Power-table memory boundaries and the OPERATE trigger](POWER-TABLE-BOUNDS.md) · [Display controls, IC5 and RF observation](PANEL-AND-RF.md)

[Original firmware issues, affected builds and evidence](STOCK-FIRMWARE-ISSUES.md)

[CPU1 settings-save timing, UART and PWM traces, RF presence and full snapshots](SAVE-TIMING.md)

[CPU1 startup below 400 µs, RF sensing limits, EEPROM rollback and readiness checklist](STARTUP-HEADROOM.md)

[Asynchronous EEPROM, telemetry under load and independent reset experiments](ASYNC-STORAGE.md)

[RA14 and RA15 protection timing, PTT scheduling and routing across 37 builds](PROTECTION-TIMING.md)

[Interrupts under load, watchdog recovery and original versus AUTO timing](../c-lab/COMBINED.md)

[Replacement processor interrupts, ADC and fault testing](../c-lab/NATIVE.md)

[Autonomous replacement firmware and switching results](../c-lab/AUTONOMOUS.md)

[Cold reset, current simulator dependencies and readiness checklist](SELF-CONTAINED.md)

[CPU2 hang tests, framed SPI2 and guest watchdog lockout](CPU2-HANG.md)

[Watchdog recovery, retained RAM, power latch and final SPI timing](WATCHDOG-RECOVERY.md)

[Reset wiring and the independent PIC32 software-reset experiment](PIC32-WARM-RESET.md)

[Remote power, independent brownout and interrupted saves](SHUTDOWN.md) · [Charged supply interruption, warning timers and repeated SPI reports](CHARGED-RESTART.md)

[CPU2 restart, missed PTT release and the update reset path](CPU2-RESTART.md)

[Supply sequencing, watchdog evidence, SPI2 restart and meter rendering](RESET-SEQUENCE.md)

[RF1 electrical path and application startup](RF1-RESET.md) | [Relay feedback and reset assumptions](CONTACT-FEEDBACK.md) | [ATU timeouts and recovery](ATU-TIMEOUT.md) · [TUNE and service overrides](P0-OVERRIDES.md) · [P0 drive compensation and RF1 switching](P0.md) · [Signal confidence](SIGNAL-CONFIDENCE.md) · [One row per build](signals.csv) · [Pin comparison](PINS.md)

[Quick start](../README.md) · [LCD bus](LCD.md) · [Buttons, LEDs and buzzer](PANEL.md) · [Relay inventory](RELAYS.md) · [Protection and control](CONTROL.md)

**[Compare all 200 CPU pins by model](PINS.md)** · [Downloadable filter](pins.html) · [Expander pins](expander-pins.csv)

Use this guide to follow a signal from an operating event to a processor pin, IC or relay. The reference is the [2011 2K-FA schematic set](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf) (group membership may be required). Numbers refer to PDF pages. The drawings identify two PIC32MX360F512L-80 devices. M denotes CPU1 and P denotes CPU2 in the [pin inventory](../evidence/gpio.csv).

| Question | Start here | Supporting data |
|---|---|---|
| What actually reaches the LCD? | [PMP transactions and screen RAM](LCD.md) | [LCD timing study](../docs/LCD-PMP-37.md) |
| Why can an LED change without a screen redraw? | [U9 and the matrix](PANEL.md) | [Per-build transitions](stock-latch.csv) |
| What is still connected in standby? | [RF routing](RELAYS.md) | [PTT switching](../c-lab/SWITCH-37.md) |
| What can inhibit the PA? | [Control lines and warnings](CONTROL.md) | [Protection evidence](../docs/PROTECTION.md) |
| How are the processors linked? | [SPI2 messages](../docs/SPI2.md) | [Loss of communication](../docs/SPI-LOSS.md) |
| What must survive an update? | [EEPROM devices](../c-lab/PHYSICAL-37.md) | [Rollback](../c-lab/REVERSIBLE-37.md) |

**Evidence limits.** The 37 stock packages cover the 2K-FA, 1.3K-FA, 1.5K-FA and Taurus variants including the 1K Taurus. A matching trace supports a common software interface. Physical connections on other revisions remain inferred. The original [1K-FA](https://ok1hra.nagano.cz/Expert_Schematic_diagramsII.pdf) is a different generation. Individual linked studies report their own sample sizes.

**Offline only.** Use disposable virtual boards. No RF, amplifier or programmer is needed. A software request does not prove the contact moved, bias disappeared or RF stopped. Neither the simulated delays nor inferred control levels establish safe timing for a physical amplifier. Keep original firmware, calibration and EEPROM backups private. [Recovery limitations](../docs/RECOVERY.md) and [persistent service flags](../docs/UNDOCUMENTED.md) apply.

The [supply wiring and recovery tests](SUPPLY-PINS.md) compare stock and replacement timing and explain the held-PTT interlock.

Try the [strict CPU2 and gated counter experiment](STRICT-PEER.md) across all 37 profiles.

Compare [original and replacement peripheral access](PERIPHERAL-AUDIT.md) for both processors across all 37 builds, including register traces, simulator dependencies and fault tests.

## 1. Power, standby and thermal control

- [Continuous carriers, cooling and thermal protection across 37 builds](CARRIER-THERMAL.md) · [Offline trace viewer](carrier-view.html)

Follow the wake sources through CPU2 supply control. Distinguish a requested supply level from voltage feedback during settling and discharge.

- [Remote shutdown arming, ADC timing and power control](ARMING.md) · [Per-build wiring](wiring.csv)
- [USB DTR/RTS, wake sources and PA supply control across 37 builds](SUPPLY.md)
- [Power levels, P1, voltage feedback and the measured 1.3K RX preset](POWER-PATH.md)
- [Supply failures, CPU2 alarm polarity, ADC and fan timing](SUPPLY-FAULTS.md)
- [RF0, supply control, protection and thermal decisions](INTERLOCKS.md) · [Original versus replacement I/O](io-gaps.csv)
- [PA supervision, STANDBY discharge and voltage telemetry across 37 builds](RAIL-SUPERVISION.md)
- [PTT before PA voltage stabilises across 37 original firmware pairs](EARLY-PTT.md)
- [PORT reads, interrupt handlers, fault tests and PA supply models](PORTS.md)

## 2. Front panel and processor communication

CPU1 scans the controls and drives the LCD. CPU2 clocks SPI2 and reports the radio inputs. Trace the message as well as the pin when a command seems late.

- [How stock firmware renders the LCD](RENDERING.md) · [Cell update maps](render-map.svg) · [37-build redraw data](render-phases.csv)
- [SPI scheduling, stale commands and module warning](SPI-ARBITRATION.md) · [Hardware confidence by function](SIGNAL-CONFIDENCE.md)
- [PTT overlap and SO2R](PTT-OVERLAP.md) · [Input selection and inhibit timing](PTT-SELECTOR.md) · [Filter writes, RA7 and cooling](BOARD-EVENTS.md)
- [Rapid PTT re-keying, CPU2 countdown and transfer commands across 37 builds](PTT-REKEY.md)

## 3. RF path, antenna selection and relay timing

Follow one band change from filter selection through the ATU to bias recovery. A GPIO transition records a command. Relay travel and residual RF need separate evidence.

- [Virtual motherboards, OC2 and band switching](BOARDS.md) · [37-build comparison](board-builds.csv)
- [Keyed filter timing, thermal control and AUX outputs](ROUTING.md) | [Interactive timeline](route-view.html)
- [2K-FA RF contacts, switching exposure, SO2R and supervised routing](RF-ROUTING.md)
- [TX inhibit across 37 builds, CAT cables and the replacement SPI handshake](TX-INHIBIT.md)
- [Analog bias circuit, SPI scheduling and CAT transmit inhibit across 37 builds](BIAS-READINESS.md)
- [Bias recovery, ATU shunt wiring, RF returning during travel and pulsed tuning](BIAS-RECOVERY.md)
- [Analog ALC, passive RF feedthrough, fine timing and TR0003 pulsed tuning](ALC-FEEDTHROUGH.md)
- [2K-FA bias timing in 2011 and 2016, PA feedback and virtual radio transactions](BIAS-DIFF.md)
- [37-build switching audit, antenna and PTT timing, and CPU1 relay interlock](SWITCH-AUDIT.md)
- [RF at the relay contacts, timer mode 2 and simulated transfer interlock](CONTACT-EXPOSURE.md)
- [Does firmware wait for RF to cease? 37-build ADC, SPI and PTT traces](RF-GATE.md)

## 4. Measurements, warnings and protection

Start with the detector chain before comparing the displayed reading with the protection inputs. Calibration can affect different consumers differently.

- [Analog detector, PA gain, ALC and cooling](ANALOG.md) · [Hardware coverage dashboard • download and open locally](coverage.html)
- [RF measurement, PEP, SWR, PA protection and cooling across 37 builds](RF-CHAIN.md) · [Read-only motherboard inspector](RF-CHAIN.md#motherboard-inspector)
- [Output protection by power level, regional gain evidence and AUTO event history](OUTPUT-LEVELS.md)
- [Power meter calibration, verification procedure and protection thresholds across 37 builds](POWER-CALIBRATION.md)
