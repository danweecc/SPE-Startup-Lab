# SPE Expert hardware reference

[SPI scheduling, stale commands and module warning](SPI-ARBITRATION.md) · [Hardware confidence by function](SIGNAL-CONFIDENCE.md)

[PTT overlap and SO2R](PTT-OVERLAP.md) · [Input selection and inhibit timing](PTT-SELECTOR.md) · [Filter writes, RA7 and cooling](BOARD-EVENTS.md)

[Rapid PTT re-keying, CPU2 countdown and transfer commands across 37 builds](PTT-REKEY.md)

[Power meter calibration, verification procedure and protection thresholds across 37 builds](POWER-CALIBRATION.md)

[Does firmware wait for RF to cease? 37-build ADC, SPI and PTT traces](RF-GATE.md)

[RF at the relay contacts, timer mode 2 and simulated transfer interlock](CONTACT-EXPOSURE.md)

[37-build switching audit, antenna and PTT timing, and CPU1 relay interlock](SWITCH-AUDIT.md)

[2K-FA bias timing in 2011 and 2016, PA feedback and virtual radio transactions](BIAS-DIFF.md)

[Analog ALC, passive RF feedthrough, fine timing and TR0003 pulsed tuning](ALC-FEEDTHROUGH.md)

[Bias recovery, ATU shunt wiring, RF returning during travel and pulsed tuning](BIAS-RECOVERY.md)

[2K-FA RF contacts, switching exposure, SO2R and supervised routing](RF-ROUTING.md)

[TX inhibit across 37 builds, CAT cables and the replacement SPI handshake](TX-INHIBIT.md)

[Analog bias circuit, SPI scheduling and CAT transmit inhibit across 37 builds](BIAS-READINESS.md)

[PTT before PA voltage stabilises across 37 original firmware pairs](EARLY-PTT.md)

[PA supervision, STANDBY discharge and voltage telemetry across 37 builds](RAIL-SUPERVISION.md)

[Power levels, P1, voltage feedback and the measured 1.3K RX preset](POWER-PATH.md)

[Supply failures, CPU2 alarm polarity, ADC and fan timing](SUPPLY-FAULTS.md)

[PORT reads, interrupt handlers, fault tests and PA supply models](PORTS.md)

[Analog detector, PA gain, ALC and cooling](ANALOG.md) · [Hardware coverage dashboard • download and open locally](coverage.html)

[RF measurement, PEP, SWR, PA protection and cooling across 37 builds](RF-CHAIN.md) · [Read-only motherboard inspector](RF-CHAIN.md#motherboard-inspector)

[Remote shutdown arming, ADC timing and power control](ARMING.md) · [Per-build wiring](wiring.csv)

[USB DTR/RTS, wake sources and PA supply control across 37 builds](SUPPLY.md)

[RF0, supply control, protection and thermal decisions](INTERLOCKS.md) · [Original versus replacement I/O](io-gaps.csv)

[Keyed filter timing, thermal control and AUX outputs](ROUTING.md) | [Interactive timeline](route-view.html)

[Virtual motherboards, OC2 and band switching](BOARDS.md) · [37-build comparison](board-builds.csv)

[How stock firmware renders the LCD](RENDERING.md) · [Cell update maps](render-map.svg) · [37-build redraw data](render-phases.csv)

[Quick start](../README.md) · [LCD bus](LCD.md) · [Buttons, LEDs and buzzer](PANEL.md) · [Relay inventory](RELAYS.md) · [Protection and control](CONTROL.md)

**[Compare all 200 CPU pins by model](PINS.md)** · [Downloadable filter](pins.html) · [Expander pins](expander-pins.csv)

Use this guide to follow a signal from an operating event to a processor pin, IC or relay. The reference is the [2011 2K-FA schematic set](https://speexpertamps.groups.io/g/main/attachment/18266/0/Expert+Exhibit+2K-FA_+Schematics.pdf) (group membership may be required). Numbers refer to PDF pages. The drawings identify two PIC32MX360F512L-80 devices. M denotes CPU1 and P denotes CPU2 in the [pin inventory](../gpio.csv).

| Question | Start here | Supporting data |
|---|---|---|
| What actually reaches the LCD? | [PMP transactions and screen RAM](LCD.md) | [LCD timing study](../LCD-PMP-37.md) |
| Why can an LED change without a screen redraw? | [U9 and the matrix](PANEL.md) | [Per-build transitions](stock-latch.csv) |
| What is still connected in standby? | [RF routing](RELAYS.md) | [PTT switching](../c-lab/SWITCH-37.md) |
| What can inhibit the PA? | [Control lines and warnings](CONTROL.md) | [Protection evidence](../PROTECTION.md) |
| How are the processors linked? | [SPI2 messages](../SPI2.md) | [Loss of communication](../SPI-LOSS.md) |
| What must survive an update? | [EEPROM devices](../c-lab/PHYSICAL-37.md) | [Rollback](../c-lab/REVERSIBLE-37.md) |

**Evidence limits.** The 37 stock packages cover the 2K-FA, 1.3K-FA, 1.5K-FA and Taurus variants including the 1K Taurus. A matching trace supports a common software interface. Physical connections on other revisions remain inferred. The original [1K-FA](https://ok1hra.nagano.cz/Expert_Schematic_diagramsII.pdf) is a different generation. Individual linked studies report their own sample sizes.

**Offline only.** Use disposable virtual boards. No RF, amplifier or programmer is needed. A software request does not prove the contact moved, bias disappeared or RF stopped. Neither the simulated delays nor inferred control levels establish safe timing for a physical amplifier. Keep original firmware, calibration and EEPROM backups private. [Recovery limitations](../RECOVERY.md) and [persistent service flags](../UNDOCUMENTED.md) apply.
